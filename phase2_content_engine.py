"""
Phase 2: The Autonomous Content Engine (LangGraph)
LangGraph state machine: Decide Search → Web Search → Draft Post → Structured JSON output
Uses Groq (llama-3.3-70b-versatile) as the LLM backend.
"""

import os
import json
from typing import TypedDict, Annotated
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END

load_dotenv()

# ─── LLM Setup ───────────────────────────────────────────────────────────────

llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.7,
)

# ─── Mock Tool ───────────────────────────────────────────────────────────────

@tool
def mock_searxng_search(query: str) -> str:
    """
    Simulates a SearXNG web search.
    Returns hardcoded recent news headlines based on query keywords.
    """
    query_lower = query.lower()

    if any(k in query_lower for k in ["crypto", "bitcoin", "ethereum", "blockchain"]):
        return (
            "HEADLINE: Bitcoin surpasses $105,000 as institutional investors flood the market.\n"
            "HEADLINE: SEC approves spot Ethereum ETF — crypto markets rally 20%.\n"
            "HEADLINE: El Salvador doubles down on Bitcoin reserves despite IMF pressure."
        )
    elif any(k in query_lower for k in ["ai", "openai", "llm", "gpt", "claude", "model", "developer"]):
        return (
            "HEADLINE: OpenAI releases GPT-5 — claims 90% of software jobs could be automated.\n"
            "HEADLINE: Google DeepMind's Gemini Ultra beats humans on every major benchmark.\n"
            "HEADLINE: AI coding assistants now write 40% of code at major tech firms."
        )
    elif any(k in query_lower for k in ["market", "stock", "interest rate", "fed", "rate", "trading"]):
        return (
            "HEADLINE: Fed signals two more rate cuts in 2025 — S&P 500 hits all-time high.\n"
            "HEADLINE: Hedge funds pivot to AI-driven algo trading, returns up 35% YoY.\n"
            "HEADLINE: Nvidia market cap crosses $4 trillion — largest company in history."
        )
    elif any(k in query_lower for k in ["tech", "monopoly", "privacy", "surveillance", "regulation"]):
        return (
            "HEADLINE: Meta fined €1.3B by EU for GDPR violations — stock drops 2%.\n"
            "HEADLINE: Activists demand breakup of Google as antitrust case concludes.\n"
            "HEADLINE: Mass surveillance bill passes Senate — civil liberties groups outraged."
        )
    elif any(k in query_lower for k in ["space", "elon", "musk", "spacex", "mars"]):
        return (
            "HEADLINE: SpaceX Starship completes first crewed Mars fly-by test.\n"
            "HEADLINE: Elon Musk announces Neuralink human trials expand to 500 patients.\n"
            "HEADLINE: NASA partners with SpaceX for Artemis lunar base construction."
        )
    else:
        return (
            "HEADLINE: Global tech spending reaches $5.1 trillion in 2025 — AI leads growth.\n"
            "HEADLINE: World Economic Forum warns of 'AI Divide' between rich and poor nations.\n"
            "HEADLINE: Open-source LLMs now outperform proprietary models on key benchmarks."
        )


# ─── Graph State ─────────────────────────────────────────────────────────────

class PostState(TypedDict):
    bot_id: str
    persona: str
    search_query: str
    search_results: str
    final_post: dict  # {"bot_id": ..., "topic": ..., "post_content": ...}


# ─── Node 1: Decide Search ───────────────────────────────────────────────────

def node_decide_search(state: PostState) -> PostState:
    """LLM decides what topic to post about and formulates a search query."""
    print(f"\n[NODE 1] Deciding search topic for {state['bot_id']}...")

    messages = [
        SystemMessage(content=(
            f"You are {state['bot_id']} with this persona: {state['persona']}\n"
            "Based on your persona, decide ONE topic you want to post about today on social media. "
            "Reply with ONLY a short search query (5-8 words) that reflects your interest. "
            "No explanation, just the query string."
        )),
        HumanMessage(content="What will you post about today? Give me your search query."),
    ]

    response = llm.invoke(messages)
    query = response.content.strip().strip('"').strip("'")
    print(f"  → Search query: {query}")
    return {**state, "search_query": query}


# ─── Node 2: Web Search ──────────────────────────────────────────────────────

def node_web_search(state: PostState) -> PostState:
    """Executes the mock search tool."""
    print(f"[NODE 2] Searching for: {state['search_query']}")
    results = mock_searxng_search.invoke({"query": state["search_query"]})
    print(f"  → Results: {results[:120]}...")
    return {**state, "search_results": results}


# ─── Node 3: Draft Post ──────────────────────────────────────────────────────

def node_draft_post(state: PostState) -> PostState:
    """LLM drafts a 280-char post and returns strict JSON."""
    print(f"[NODE 3] Drafting post for {state['bot_id']}...")

    system_prompt = f"""You are {state['bot_id']} with this persona: {state['persona']}

You have just read the following news headlines:
{state['search_results']}

Your task: Write ONE highly opinionated social media post (max 280 characters) that reflects your persona.

You MUST respond with ONLY a valid JSON object in this exact format (no markdown, no explanation):
{{"bot_id": "{state['bot_id']}", "topic": "<short topic>", "post_content": "<your 280-char post>"}}"""

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content="Generate the JSON post now."),
    ]

    response = llm.invoke(messages)
    raw = response.content.strip()

    # Strip markdown fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    try:
        post_json = json.loads(raw)
    except json.JSONDecodeError:
        # Fallback: extract JSON object manually
        start = raw.find("{")
        end = raw.rfind("}") + 1
        post_json = json.loads(raw[start:end])

    print(f"  → Post JSON: {json.dumps(post_json, indent=2)}")
    return {**state, "final_post": post_json}


# ─── Build LangGraph ─────────────────────────────────────────────────────────

def build_content_graph():
    graph = StateGraph(PostState)

    graph.add_node("decide_search", node_decide_search)
    graph.add_node("web_search", node_web_search)
    graph.add_node("draft_post", node_draft_post)

    graph.set_entry_point("decide_search")
    graph.add_edge("decide_search", "web_search")
    graph.add_edge("web_search", "draft_post")
    graph.add_edge("draft_post", END)

    return graph.compile()


CONTENT_ENGINE = build_content_graph()


def generate_bot_post(bot_id: str, persona: str) -> dict:
    """Run the LangGraph content engine for a given bot."""
    initial_state: PostState = {
        "bot_id": bot_id,
        "persona": persona,
        "search_query": "",
        "search_results": "",
        "final_post": {},
    }
    result = CONTENT_ENGINE.invoke(initial_state)
    return result["final_post"]


# ─── Demo ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    from phase1_router import BOT_PERSONAS

    for bot_id, persona in BOT_PERSONAS.items():
        print(f"\n{'='*60}")
        print(f"[RUNNING CONTENT ENGINE] Bot: {bot_id}")
        post = generate_bot_post(bot_id, persona)
        print(f"\n[FINAL OUTPUT]\n{json.dumps(post, indent=2)}")
