"""LangGraph StateGraph definition for the coding agent."""
from typing import TypedDict, Optional, Annotated
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, ToolMessage
import operator
import os
from dotenv import load_dotenv

from agent.prompts import PLANNER_SYSTEM_PROMPT, CODER_SYSTEM_PROMPT, PUBLISHER_SYSTEM_PROMPT
from agent.tools import AGENT_TOOLS

load_dotenv()


class AgentState(TypedDict):
    """State definition for the coding agent."""
    messages: Annotated[list, operator.add]
    plan: str
    files_changed: list[str]
    session_id: str
    needs_review: bool
    github_pat: Optional[str]
    repo_url: Optional[str]
    iteration_count: int
    pr_result: Optional[str]


def planner_node(state: AgentState):
    """Generates the plan. Skips if user is approving."""
    print("📋 Planning phase...")
    print(f"DEBUG: Messages count: {len(state['messages'])}")
    
    # Robust approval check: Look for "approve" in the last HUMAN message
    human_msgs = [m for m in state['messages'] if isinstance(m, HumanMessage)]
    if human_msgs:
        last_human = human_msgs[-1]
        content = str(last_human.content).lower()
        if "approve" in content:
            print(f"⏩ Skipping planning (approval detected in: '{content}')")
            return {}
            
    api_key = os.getenv("GOOGLE_API_KEY")
    model = ChatGoogleGenerativeAI(
        model="gemini-2.0-flash",
        google_api_key=api_key,
        temperature=0.3
    )
    
    # Initialize Sandbox & Clone Repo (for better planning context)
    repo_files = ""
    session_id = state.get("session_id")
    if session_id:
        try:
            from agent.tools import get_sandbox
            print("📦 Initializing sandbox for planning context...")
            sandbox = get_sandbox(session_id) # Triggers auto-clone
            
            # List files to give context to Planner
            res = sandbox.commands.run("find /home/user/repo -maxdepth 5 -not -path '*/.*' -not -path '*/node_modules*'")
            if res.exit_code == 0:
                files_list = res.stdout.strip()
                if files_list:
                    repo_files = f"\n\n**Current Repository Structure:**\n{files_list}"
        except Exception as e:
            print(f"⚠️ Failed to get repo context: {e}")

    # Sanitize history: Filter out empty AI messages (tool calls) that confuse the Planner model
    clean_history = []
    for m in state["messages"]:
        # Skip empty AIMessages or ToolMessages that might confuse the model if untrained
        # Actually, keep ToolMessages if they are valid.
        if isinstance(m, AIMessage) and not m.content:
            continue
        clean_history.append(m)
        
    # Update prompt with file context
    full_prompt = PLANNER_SYSTEM_PROMPT + repo_files
    messages = [SystemMessage(content=full_prompt), *clean_history]
    response = model.invoke(messages)
    
    print(f"✅ Plan created:\n{response.content}\n")
    
    return {
        "messages": [AIMessage(content=f"**Plan:**\n{response.content}")],
        "plan": response.content
    }


def coder_node(state: AgentState):
    """Executes the code changes. Does NOT create PRs."""
    print("💻 Coding phase...")
    
    api_key = os.getenv("GOOGLE_API_KEY")
    
    # Exclude create_pr tool - Coder should NOT create PRs
    coding_tools = [t for t in AGENT_TOOLS if t.name != "create_pr"]
    
    model = ChatGoogleGenerativeAI(
        model="gemini-2.0-flash",
        google_api_key=api_key,
        temperature=0.1
    )
    model_with_tools = model.bind_tools(coding_tools)
    
    messages = [
        SystemMessage(content=CODER_SYSTEM_PROMPT),
        SystemMessage(content=f"**Current Plan:**\n{state.get('plan', 'No plan')}"),
        *state["messages"]
    ]
    
    response = model_with_tools.invoke(messages)
    print("✅ Coder response received")
    
    # Execute tool calls if any
    messages_to_add = [response]
    files_changed = state.get("files_changed", [])
    
    if hasattr(response, 'tool_calls') and response.tool_calls:
        print(f"🔧 Executing {len(response.tool_calls)} tool(s)...")
        
        for tool_call in response.tool_calls:
            tool_name = tool_call.get('name', 'unknown')
            tool_args = tool_call.get('args', {})
            print(f"  - Running: {tool_name}")
            
            tool_func = next((t for t in coding_tools if t.name == tool_name), None)
            
            if tool_func:
                try:
                    # Always inject session_id
                    tool_args['session_id'] = state.get('session_id', 'default')
                    
                    # Track file changes
                    if tool_name == 'write_file' and 'path' in tool_args:
                        if tool_args['path'] not in files_changed:
                            files_changed.append(tool_args['path'])
                    
                    result = tool_func.invoke(tool_args)
                    print(f"    ✅ Result: {str(result)}...")
                    messages_to_add.append(ToolMessage(
                        tool_call_id=tool_call['id'],
                        content=f"Tool result: {str(result)}"
                    ))
                except Exception as e:
                    print(f"    ❌ Error: {e}")
                    messages_to_add.append(ToolMessage(
                        tool_call_id=tool_call['id'],
                        content=f"Tool error: {str(e)}"
                    ))
    
    # Increment iteration count
    iteration_count = state.get("iteration_count", 0) + 1
    
    # Check if coder says "I am done" OR if we've written files successfully
    content = str(response.content).lower() if response.content else ""
    is_done = (
        "i am done" in content or 
        "✅" in content or
        len(files_changed) > 0 or  # Files were modified = task done
        iteration_count >= 3  # Safety limit
    )
    
    print(f"   📊 Iteration: {iteration_count}, Files changed: {len(files_changed)}, Done: {is_done}")
    
    return {
        "messages": messages_to_add,
        "files_changed": files_changed,
        "needs_review": is_done,
        "iteration_count": iteration_count
    }


def publisher_node(state: AgentState):
    """Creates the Pull Request. Only called after approval."""
    print("🚀 Publishing to GitHub...")
    
    api_key = os.getenv("GOOGLE_API_KEY")
    
    # Only give it the PR tool
    pr_tool = [t for t in AGENT_TOOLS if t.name == "create_pr"]
    
    model = ChatGoogleGenerativeAI(
        model="gemini-2.0-flash",
        google_api_key=api_key
    )
    model_with_tools = model.bind_tools(pr_tool)
    
    messages = [
        SystemMessage(content=PUBLISHER_SYSTEM_PROMPT),
        HumanMessage(content="The user approved the changes. Create the PR now.")
    ]
    
    response = model_with_tools.invoke(messages)
    print("✅ Publisher response received")
    
    # Execute create_pr tool
    messages_to_add = [response]
    
    if hasattr(response, 'tool_calls') and response.tool_calls:
        for tool_call in response.tool_calls:
            tool_name = tool_call.get('name', 'unknown')
            tool_args = tool_call.get('args', {})
            
            if tool_name == 'create_pr':
                print(f"  - Creating PR...")
                tool_func = next((t for t in pr_tool if t.name == tool_name), None)
                
                if tool_func:
                    try:
                        # Inject session_id
                        tool_args['session_id'] = state.get('session_id', 'default')
                        result = tool_func.invoke(tool_args)
                        print(f"    ✅ PR Created: {str(result)}")
                        messages_to_add.append(ToolMessage(
                            tool_call_id=tool_call['id'],
                            content=f"✅ PR Created: {str(result)}"
                        ))
                        # Return result for webhook
                        return {
                            "messages": messages_to_add,
                            "pr_result": str(result)
                        }
                    except Exception as e:
                        print(f"    ❌ Error: {e}")
                        messages_to_add.append(ToolMessage(
                            tool_call_id=tool_call['id'],
                            content=f"❌ PR Error: {str(e)}"
                        ))
                        return {
                            "messages": messages_to_add,
                            "pr_result": f"❌ Error: {str(e)}"
                        }
    
    return {"messages": messages_to_add}


def human_review_node(state: AgentState):
    """Passive wait node - just marks that we're waiting for review."""
    print(f"👤 Waiting for human review...")
    files = state.get('files_changed', [])
    print(f"   Files changed: {files}")
    # Return files_changed so webhook knows what happened (and doesn't skip processing)
    return {"files_changed": files}


def router(state: AgentState):
    """Decides next step: Publisher (approve) or Coder (reject/continue)."""
    messages = state["messages"]
    
    if messages:
        last_msg = messages[-1]
        if hasattr(last_msg, 'content'):
            content = str(last_msg.content).lower()
            if "approve" in content:
                print("🔀 Routing to: Publisher")
                return "publisher"
            elif "reject" in content:
                print("🔀 Routing to: Coder (rejected)")
                return "coder"
    
    # Default: check if needs review
    if state.get("needs_review"):
        print("🔀 Routing to: End (waiting for review)")
        return "end"
    
    return "coder"


def check_coder_progress(state: AgentState):
    """Decides if coder should continue or go to review."""
    if state.get("needs_review"):
        return "human_review"
    return "coder"


def check_after_planner(state: AgentState):
    """Skip coder if user is approving."""
    # Check robustly for approval in last human message (similar to planner_node)
    human_msgs = [m for m in state['messages'] if isinstance(m, HumanMessage)]
    if human_msgs:
        last_human = human_msgs[-1]
        content = str(last_human.content).lower()
        if "approve" in content:
             return "publisher"  # Skip directly to publisher
    return "coder"


def create_agent_graph():
    """Create and compile the agent graph."""
    print("🔧 Building agent graph...")
    
    workflow = StateGraph(AgentState)
    
    # Add nodes
    workflow.add_node("planner", planner_node)
    workflow.add_node("coder", coder_node)
    workflow.add_node("publisher", publisher_node)
    workflow.add_node("human_review", human_review_node)
    
    # Set entry point
    workflow.set_entry_point("planner")
    
    # Planner -> conditional (coder or skip to human_review if approving)
    workflow.add_conditional_edges(
        "planner",
        check_after_planner,
        {
            "coder": "coder",
            "publisher": "publisher"
        }
    )
    
    # Coder -> conditional (continue coding or go to review)
    workflow.add_conditional_edges(
        "coder",
        check_coder_progress,
        {
            "coder": "coder",
            "human_review": "human_review"
        }
    )
    
    # Human Review -> conditional (publisher or coder)
    workflow.add_conditional_edges(
        "human_review",
        router,
        {
            "publisher": "publisher",
            "coder": "coder",
            "end": END
        }
    )
    
    # Publisher -> END
    workflow.add_edge("publisher", END)
    
    # Initialize checkpointer
    memory = MemorySaver()
    
    # Compile
    app = workflow.compile(checkpointer=memory, debug=False)
    
    print("✅ Agent graph compiled with memory persistence")
    
    return app


# Create the default agent graph instance
agent_graph = create_agent_graph()

