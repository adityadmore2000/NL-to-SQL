import os
from typing import Annotated, Optional, Literal
from pydantic import BaseModel, Field
from langchain_ollama import ChatOllama
from langchain_community.utilities import SQLDatabase
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt, Command
from llama_index.core import Settings
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.llms.ollama import Ollama

from llama_index.core.schema import TextNode
from llama_index.core import VectorStoreIndex

import os
from dotenv import load_dotenv

load_dotenv()


user = os.getenv("DB_USER")
password = os.getenv("DB_PASS")
host = os.getenv("DB_HOST")
port = os.getenv("DB_PORT")
db_name = os.getenv("DB_NAME")

# Construct the URL securely
DB_URL = f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db_name}"
db = SQLDatabase.from_uri(DB_URL)

# Multi-Model Orchestration (Ollama)
router_llm = ChatOllama(model="deepseek-r1:1.5b", temperature=0)
smart_llm = ChatOllama(model="gemma3:4b", temperature=0)


table_names = ["customers", "orders", "products"]
table_nodes = []

for table in table_names:
    ddl = db.get_table_info([table])
    table_nodes.append(TextNode(text=ddl, metadata={"table": table}))


Settings.embed_model = OllamaEmbedding(model_name="nomic-embed-text")
Settings.llm = Ollama(model="deepseek-r1:1.5b")

obj_index = VectorStoreIndex(table_nodes)
retriever = obj_index.as_retriever(similarity_top_k=2)

def get_pruned_schema(query: str):
    nodes = retriever.retrieve(query)
    return "\n".join([n.get_content() for n in nodes])

# STATE DEFINITION
class AgentState(BaseModel):
    question: str
    generated_sql: Optional[str] = None
    query_result: Optional[str] = None
    error: Optional[str] = None
    retry_count: int = 0
    complexity: Literal["simple", "complex"] = "simple"


def router_node(state: AgentState):
    """DeepSeek-R1 1.5b: Fast analysis to set complexity."""
    prompt = f"Categorize this SQL task: 'simple' or 'complex'? Question: {state.question}"
    res = router_llm.invoke(prompt).content.lower()
    complexity = "complex" if "complex" in res else "simple"
    return {"complexity": complexity}

def generate_sql_node(state: AgentState):
    """Gemma 3 4b: High-reasoning SQL generation."""
    schema = get_pruned_schema(state.question)
    
    # Self correction context
    err_msg = f"\nERROR IN PREVIOUS ATTEMPT: {state.error}\nFAILED SQL: {state.generated_sql}" if state.error else ""
    
    sys_msg = (
        f"You are a Senior PostgreSQL DBA. Use this schema:\n{schema}\n{err_msg}\n"
        "Rules: Return ONLY the SQL string. No markdown. No explanations."
    )
    
    res = smart_llm.invoke([("system", sys_msg), ("human", state.question)])
    
    sql = res.content.split("</think>")[-1].strip().replace("```sql", "").replace("```", "")
    return {"generated_sql": sql, "error": None}

def human_review_node(state: AgentState):
    """Safety Gate with Logic Visibility."""
    print("\n" + "="*30)
    print("📋 AGENT LOGIC (Internal Monologue)")
    print(f"Proposed SQL: {state.generated_sql}")
    print("="*30)
    user_input = interrupt("Type 'approve' to run, or provide correction feedback:")
    
    if user_input.lower() == "approve":
        return Command(goto="execute_sql")
    return Command(goto="generate_sql", update={"error": f"User Feedback: {user_input}"})

def execute_sql_node(state: AgentState):
    """Database Execution."""
    try:
        res = db.run(state.generated_sql)
        return {"query_result": str(res), "error": None}
    except Exception as e:
        # Pass the clean error back to the LLM for self-correction
        return {"error": str(e).split('\n')[0], "retry_count": state.retry_count + 1}

# 5. GRAPH ORCHESTRATION
workflow = StateGraph(AgentState)

workflow.add_node("router", router_node)
workflow.add_node("generate_sql", generate_sql_node)
workflow.add_node("human_review", human_review_node)
workflow.add_node("execute_sql", execute_sql_node)

workflow.add_edge(START, "router")
workflow.add_edge("router", "generate_sql")
workflow.add_edge("generate_sql", "human_review")


workflow.add_conditional_edges(
    "execute_sql", 
    lambda x: "generate_sql" if x.error and x.retry_count < 3 else END
)

app = workflow.compile(checkpointer=MemorySaver())

import uuid


thread_id = str(uuid.uuid4())
config = {"configurable": {"thread_id": thread_id}}

# Start the Graph
print(f"--- Starting Agent (Thread: {thread_id}) ---")
initial_input = {"question": "Which electronics are currently out of stock?"}

# using stream to see the nodes executing in real-time
for event in app.stream(initial_input, config, stream_mode="values"):
    # This prints the state as it updates
    if "generated_sql" in event and event["generated_sql"]:
        print(f"Current SQL: {event['generated_sql']}")

while True:
    state = app.get_state(config)
    
    # HITL Checkpoint
    if state.next:
        print("\n--- HUMAN INTERVENTION REQUIRED ---")
        user_feedback = input("Type 'approve' to execute, or enter feedback to fix: ")
        

        for event in app.stream(Command(resume=user_feedback), config, stream_mode="values"):
            if "query_result" in event and event["query_result"]:
                print(f"\n✅ Result: {event['query_result']}")
    else:

        print("\n--- Workflow Complete ---")
        break