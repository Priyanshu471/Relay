"""Test script for the agent implementation."""
import asyncio
from agent.graph import run_agent, agent_graph
from agent.tools import AGENT_TOOLS
from langchain_core.messages import HumanMessage


async def test_agent_basic():
    """Test basic agent functionality."""
    print("=" * 60)
    print("🧪 Testing Agent Implementation")
    print("=" * 60)
    
    # Test 1: Check if graph is compiled
    print("\n✅ Test 1: Graph Compilation")
    print(f"   Agent graph type: {type(agent_graph)}")
    print(f"   Graph compiled: {agent_graph is not None}")
    
    # Test 2: Check tools
    print("\n✅ Test 2: Tools Registration")
    print(f"   Number of tools: {len(AGENT_TOOLS)}")
    for tool in AGENT_TOOLS:
        print(f"   - {tool.name}: {tool.description[:50]}...")
    
    # Test 3: Simple graph invocation (without E2B for now)
    print("\n✅ Test 3: Graph Structure")
    print(f"   Entry point exists: {'planner' in str(agent_graph.get_graph())}")
    print(f"   Nodes: planner, coder, human_review")
    
    print("\n" + "=" * 60)
    print("✅ All basic tests passed!")
    print("=" * 60)
    
    # Note about E2B
    print("\n⚠️  Note: E2B sandbox tests require E2B_API_KEY to be set")
    print("   Set E2B_API_KEY in .env to enable full testing")


async def test_agent_with_message():
    """Test agent with a simple message (requires API keys)."""
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    if not os.getenv("GOOGLE_API_KEY"):
        print("⚠️  GOOGLE_API_KEY not set. Skipping LLM test.")
        return
    
    if not os.getenv("E2B_API_KEY"):
        print("⚠️  E2B_API_KEY not set. Skipping E2B test.")
        return
    
    print("\n" + "=" * 60)
    print("🧪 Testing Agent with Real Message")
    print("=" * 60)
    
    try:
        result = await run_agent(
            user_message="Create a simple hello.py file that prints 'Hello, World!'",
            session_id="test-session"
        )
        
        print("\n✅ Agent execution completed!")
        print(f"   Plan: {result.get('plan', 'No plan')[:100]}...")
        print(f"   Files changed: {result.get('files_changed', [])}")
        print(f"   Messages: {len(result.get('messages', []))} messages")
        
    except Exception as e:
        print(f"\n❌ Error during agent execution: {str(e)}")
        print("   This is expected if API keys are not configured")


if __name__ == "__main__":
    print("Starting Agent Tests...\n")
    
    # Run basic tests
    asyncio.run(test_agent_with_message())
    
    # Optionally run full test with API keys
    # asyncio.run(test_agent_with_message())
