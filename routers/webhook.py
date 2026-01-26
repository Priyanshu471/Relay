"""Telegram webhook router for handling bot updates."""
from fastapi import APIRouter, Request, BackgroundTasks, Depends
from sqlalchemy.orm import Session
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
import os
import logging
from dotenv import load_dotenv

from database import get_db, SessionLocal
from models import User, ActiveSession, ContextFile, SessionStatus
from agent.graph import agent_graph
from agent.tools import get_sandbox, close_sandbox
from e2b_code_interpreter import Sandbox
from credential_utils import delete_user_credentials
from langchain_core.messages import HumanMessage
from utils.github_api import fetch_user_repos
from encryption import decrypt_token
import asyncio

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["Telegram"])

# Global telegram application instance
ptb_application: Application = None


HELP_TEXT = """
🤖 *Continuity Chat Commands*

/start - Check status / Login
/new - Clear context & Start fresh
/repos - Select repository
/files - Browse files
/help - Show this message
/stop - Emergency stop
/logout - Logout

_Just type your coding request to get started!_
"""

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show help message."""
    await update.message.reply_text(HELP_TEXT, parse_mode="Markdown")


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle /start command.
    Checks if user exists in DB, prompts for GitHub token if not.
    """
    telegram_id = str(update.effective_user.id)
    
    # Get database session (we'll need to pass this differently)
    # For now, we'll use a simple approach
    from database import SessionLocal
    db = SessionLocal()
    
    try:
        user = db.query(User).filter(User.telegram_id == telegram_id).first()
        
        # Check if user exists AND has credentials
        if not user or not user.github_pat:
            await update.message.reply_text(
                "👋 Welcome to Continuity Chat!\n\n"
                "I'm your remote AI coding assistant. Before we start, I need some information:\n\n"
                "Please reply with your **GitHub Personal Access Token** (PAT) so I can access your repositories.\n\n"
                "You can create one at: https://github.com/settings/tokens\n\n"
                "Format: Just paste the token in your next message."
            )
        else:
            await update.message.reply_text(
                f"👋 Welcome back!\n\n"
                f"I'm ready to help you code remotely.\n\n"
                f"{HELP_TEXT}",
                parse_mode="Markdown"
            )
    finally:
        db.close()


async def repos_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle /repos command.
    Shows list of user's GitHub repositories for selection.
    """
    telegram_id = str(update.effective_user.id)
    
    from database import SessionLocal
    db = SessionLocal()
    
    try:
        user = db.query(User).filter(User.telegram_id == telegram_id).first()
        if not user or not user.github_pat:
            await update.message.reply_text(
                "❌ Please use /start first and provide your GitHub token."
            )
            return
        
        # Decrypt PAT and fetch repos
        try:
            pat = decrypt_token(user.github_pat)
        except Exception as e:
            logger.error(f"Failed to decrypt token: {e}")
            await update.message.reply_text(
                "❌ Failed to decrypt your GitHub token.\n\n"
                "This usually happens when the encryption key changes.\n\n"
                "Please use /logout and then /start to re-register your token."
            )
            return
        
        repos = await fetch_user_repos(pat, limit=10)
        
        if repos is None:
            await update.message.reply_text(
                "❌ Failed to fetch repositories. Please check your GitHub token."
            )
            return
        
        if not repos:
            await update.message.reply_text(
                "⚠️ No repositories found on your GitHub account."
            )
            return
        
        # Create inline keyboard with repo buttons
        keyboard = []
        for repo in repos:
            desc = repo.get('description') or "No description"
            button_text = f"📦 {repo['name']}"
            # Use full_name (e.g., "user/repo") instead of full URL to stay under Telegram's 64 byte limit
            callback_data = f"set_repo:{repo['full_name']}"
            keyboard.append([InlineKeyboardButton(button_text, callback_data=callback_data)])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "📚 **Select a repository:**\n\nChoose which repository to work on:",
            reply_markup=reply_markup
        )
        
    finally:
        db.close()


async def files_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle /files command.
    Lists files in the current session's sandbox with inline keyboard.
    """
    telegram_id = str(update.effective_user.id)
    
    from database import SessionLocal
    db = SessionLocal()
    
    try:
        # Find user
        user = db.query(User).filter(User.telegram_id == telegram_id).first()
        if not user:
            await update.message.reply_text("❌ Please use /start first to register.")
            return
        
        # Find active session (include IDLE sessions since they may have a sandbox)
        session = db.query(ActiveSession).filter(
            ActiveSession.user_id == user.id
        ).order_by(ActiveSession.created_at.desc()).first()
        
        if not session or not session.e2b_sandbox_id:
            await update.message.reply_text(
                "❌ No active session found.\n\n"
                "Start a coding task first, and I'll create a sandbox for you!"
            )
            return
        
        # Connect to E2B sandbox directly (fast approach)
        try:
            sandbox = Sandbox.connect(session.e2b_sandbox_id)
            
            # List root directory
            result = sandbox.commands.run("ls -F /home")
            files = result.stdout.strip().split('\n') if result.stdout else []
            
            # Create inline keyboard
            keyboard = []
            for file in files:
                if file:
                    file = file.strip()
                    if file.endswith('/'):
                        # Directory
                        callback_data = f"dir:/home/{file[:-1]}"
                        keyboard.append([InlineKeyboardButton(f"📁 {file}", callback_data=callback_data)])
                    else:
                        # File
                        callback_data = f"read:/home/{file}"
                        keyboard.append([InlineKeyboardButton(f"📄 {file}", callback_data=callback_data)])
            
            if not keyboard:
                keyboard.append([InlineKeyboardButton("📁 Empty directory", callback_data="noop")])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(
                "📂 Root Directory (/home):\n\nClick to explore:",
                reply_markup=reply_markup
            )
            
        except Exception as e:
            logger.error(f"Error accessing sandbox: {e}")
            await update.message.reply_text(f"❌ Error accessing sandbox: {str(e)}")
            
    finally:
        db.close()


async def callback_query_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle callback queries from inline keyboards.
    Supports: dir:path, read:path, pin:path
    """
    query = update.callback_query
    await query.answer()
    
    data = query.data
    telegram_id = str(update.effective_user.id)
    
    from database import SessionLocal
    db = SessionLocal()
    
    try:
        # Get user
        user = db.query(User).filter(User.telegram_id == telegram_id).first()
        if not user:
            await query.edit_message_text("❌ User not found. Use /start first.")
            return
        
        # Handle different callback types
        if data.startswith("set_repo:"):
            # Set repository for session - doesn't need existing session
            # Format: set_repo:owner/repo
            repo_full_name = data[9:]  # Remove "set_repo:" prefix
            
            if "/" not in repo_full_name:
                await query.edit_message_text("❌ Invalid repository data")
                return
            
            # Construct GitHub URL from full_name
            repo_url = f"https://github.com/{repo_full_name}"
            repo_name = repo_full_name.split("/")[1]  # Get repo name from "owner/repo"
            
            # Create or update session with repo
            session = db.query(ActiveSession).filter(
                ActiveSession.user_id == user.id
            ).order_by(ActiveSession.created_at.desc()).first()
            
            if not session or session.status == SessionStatus.STOPPED:
                # Create new session
                session = ActiveSession(
                    user_id=user.id,
                    repo_url=repo_url,
                    status=SessionStatus.IDLE
                )
                db.add(session)
                
            # Update session status
            session.repo_url = repo_url
            session.status = SessionStatus.IDLE
            db.commit()
            
            await query.edit_message_text(f"✅ Repository set to: *{repo_full_name}*\n\nYou can now assign tasks!", parse_mode="Markdown")
            return

        elif data.startswith("action:"):
            action = data.split(":")[1]
            
            if action == "reject":
                await query.message.reply_text("❌ Rejected. Please reply with the reason/changes needed.")
                return

            if action == "approve":
                # Find session
                session = db.query(ActiveSession).filter(
                    ActiveSession.user_id == user.id
                ).order_by(ActiveSession.created_at.desc()).first()
                
                if not session:
                    await query.edit_message_text("❌ No active session.")
                    return
                
                try:
                    pat = decrypt_token(user.github_pat)
                except:
                    await query.message.reply_text("❌ Error decrypting token.")
                    return

                await query.message.reply_text("🔄 Approved via button. Resuming agent...")
                
                # Start agent
                asyncio.create_task(
                    run_agent_background(
                        user.id,
                        session.id,
                        "approve",
                        update.effective_chat.id,
                        pat,
                        session.repo_url
                    )
                )
                return
        
        # For all other callbacks, we need an active session with sandbox
        session = db.query(ActiveSession).filter(
            ActiveSession.user_id == user.id,
            ActiveSession.status != SessionStatus.IDLE
        ).first()
        
        if not session or not session.e2b_sandbox_id:
            await query.edit_message_text("❌ No active session.")
            return
        
        sandbox = Sandbox(sandbox_id=session.e2b_sandbox_id)
        
        if data.startswith("dir:"):
            # List directory
            path = data[4:]
            result = sandbox.commands.run(f"ls -F {path}")
            files = result.stdout.strip().split('\n') if result.stdout else []
            
            keyboard = []
            # Add "up" button
            if path != "/home" and path != "/":
                parent_path = os.path.dirname(path)
                keyboard.append([InlineKeyboardButton("⬆️ Up", callback_data=f"dir:{parent_path}")])
            
            for file in files:
                if file:
                    file = file.strip()
                    full_path = os.path.join(path, file.rstrip('/'))
                    
                    if file.endswith('/'):
                        # Directory
                        keyboard.append([
                            InlineKeyboardButton(f"📁 {file}", callback_data=f"dir:{full_path}")
                        ])
                    else:
                        # File - add read and pin buttons
                        keyboard.append([
                            InlineKeyboardButton(f"📄 {file}", callback_data=f"read:{full_path}"),
                            InlineKeyboardButton("📌", callback_data=f"pin:{full_path}")
                        ])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(
                f"📂 {path}:\n\nClick to explore:",
                reply_markup=reply_markup
            )
        
        elif data.startswith("read:"):
            # Read file
            path = data[5:]
            try:
                content = sandbox.filesystem.read(path)
                
                if len(content) < 4000:
                    # Send as message
                    await query.edit_message_text(
                        f"📄 **{os.path.basename(path)}**\n\n```\n{content}\n```"
                    )
                else:
                    # Send as file
                    await query.message.reply_document(
                        document=content.encode(),
                        filename=os.path.basename(path),
                        caption=f"📄 {path} (file too large for inline display)"
                    )
                    await query.edit_message_text(f"📄 Sent {path} as file")
            except Exception as e:
                await query.edit_message_text(f"❌ Error reading file: {str(e)}")
        
        elif data.startswith("pin:"):
            # Pin file to context
            path = data[4:]
            
            # Check if already pinned
            existing = db.query(ContextFile).filter(
                ContextFile.session_id == session.id,
                ContextFile.file_path == path
            ).first()
            
            if existing:
                await query.answer("Already pinned!", show_alert=True)
            else:
                context_file = ContextFile(
                    session_id=session.id,
                    file_path=path
                )
                db.add(context_file)
                db.commit()
                await query.answer(f"📌 Pinned: {os.path.basename(path)}", show_alert=True)
        
        elif data.startswith("set_repo:"):
            # Set repository for session
            # Format: set_repo:owner/repo
            repo_full_name = data[9:]  # Remove "set_repo:" prefix
            
            if "/" not in repo_full_name:
                await query.edit_message_text("❌ Invalid repository data")
                return
            
            # Construct GitHub URL from full_name
            repo_url = f"https://github.com/{repo_full_name}"
            repo_name = repo_full_name.split("/")[1]  # Get repo name from "owner/repo"
            
            # Create or update session with repo
            session = db.query(ActiveSession).filter(
                ActiveSession.user_id == user.id
            ).order_by(ActiveSession.created_at.desc()).first()
            
            if not session or session.status == SessionStatus.STOPPED:
                # Create new session
                session = ActiveSession(
                    user_id=user.id,
                    repo_url=repo_url,
                    status=SessionStatus.IDLE
                )
                db.add(session)
            else:
                # Update existing session
                session.repo_url = repo_url
            
            db.commit()
            
            await query.edit_message_text(
                f"✅ **Repository set to:** {repo_name}\n\n"
                f"What task should I work on?"
            )
        
        else:
            await query.edit_message_text("❌ Unknown action")
            
    except Exception as e:
        logger.error(f"Callback error: {e}")
        await query.edit_message_text(f"❌ Error: {str(e)}")
    finally:
        db.close()


# Helper for safe message sending
async def send_safe_message(bot, chat_id, text, **kwargs):
    """Send message with Markdown support, falling back to plain text if failed."""
    # Convert Gemini bold (**) to Telegram bold (*)
    md_text = text.replace("**", "*")
    
    try:
        await bot.send_message(
            chat_id=chat_id,
            text=md_text,
            parse_mode="Markdown",
            **kwargs
        )
    except Exception as e:
        logger.warning(f"Markdown send failed, falling back to plain text: {e}")
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=text,
                **kwargs
            )
        except Exception as e2:
            logger.error(f"Failed to send message: {e2}")


async def run_agent_background(user_id: int, session_id: str, message: str, chat_id: int, github_pat: str, repo_url: str):
    """Background task to run the agent with real-time streaming updates."""
    db = SessionLocal()
    stopped = False  # Track if we've been stopped
    
    try:
        logger.info(f"Running agent for user {user_id}, session {session_id}")
        
        # Send initial status
        status_msg = None
        if ptb_application:
            status_msg = await ptb_application.bot.send_message(
                chat_id=chat_id,
                text="🧠 Agent starting..."
            )
        
        # Prepare inputs for streaming with decrypted PAT
        inputs = {
            "messages": [HumanMessage(content=message)],
            "plan": "",
            "files_changed": [],
            "visual_preview": None,
            "session_id": session_id,
            "needs_review": False,
            "github_pat": github_pat,  # Already decrypted in webhook
            "repo_url": repo_url  # Repository to work on
        }
        
        config = {"configurable": {"thread_id": session_id}}
        
        # Stream the agent execution
        async for event in agent_graph.astream(inputs, config, stream_mode="updates"):
            
            # *** KILL SWITCH CHECK ***
            current_session = db.query(ActiveSession).filter(
                ActiveSession.id == session_id
            ).first()
            
            if current_session and current_session.status == SessionStatus.STOPPED:
                logger.info(f"Session {session_id} stopped by user")
                stopped = True
                if ptb_application:
                    await ptb_application.bot.send_message(
                        chat_id=chat_id,
                        text="🛑 Agent execution aborted by user."
                    )
                # Clean up sandbox
                if current_session.e2b_sandbox_id:
                    try:
                        close_sandbox(session_id)
                    except Exception as e:
                        logger.error(f"Error closing sandbox: {e}")
                break  # Exit the streaming loop immediately
            
            # *** STREAMING UPDATES ***
            # Only process if not stopped
            if not stopped:
                for node_name, node_output in event.items():
                    logger.info(f"Node completed: {node_name}")
                    
                    if not node_output:
                        continue
                    
                    if ptb_application:
                        if node_name == "planner":
                            plan_text = node_output.get("plan", "")
                            if plan_text:
                                if len(plan_text) > 3000:
                                    plan_text = plan_text[:3000] + "..."
                                await send_safe_message(
                                    ptb_application.bot,
                                    chat_id,
                                    f"📋 *Plan Created:*\n\n{plan_text}"
                                )
                        
                        elif node_name == "coder":
                            await ptb_application.bot.send_message(
                                chat_id=chat_id,
                                text="💻 Coding in progress..."
                            )
                        
                        elif node_name == "publisher":
                            await ptb_application.bot.send_message(
                                chat_id=chat_id,
                                text="🚀 Creating Pull Request..."
                            )
                            
                            if node_output and "pr_result" in node_output:
                                await send_safe_message(
                                    ptb_application.bot,
                                    chat_id,
                                    node_output['pr_result']
                                )
                        
                        elif node_name == "human_review":
                            files_changed = []
                            if node_output:
                                files_changed = node_output.get("files_changed", [])
                            if not files_changed:
                                files_changed = inputs.get("files_changed", [])
                            
                            files_text = "\n".join([f"  - `{f}`" for f in files_changed]) if files_changed else "  (none)"
                            
                            # Add buttons for easy interaction
                            keyboard = [
                                [
                                    InlineKeyboardButton("✅ Approve", callback_data="action:approve"),
                                    InlineKeyboardButton("❌ Reject", callback_data="action:reject")
                                ]
                            ]
                            reply_markup = InlineKeyboardMarkup(keyboard)
                            
                            await send_safe_message(
                                ptb_application.bot,
                                chat_id,
                                f"✅ *Task Complete!*\n\n*Files changed:*\n{files_text}\n\nPlease review and convert or click below:",
                                reply_markup=reply_markup
                            )
                            
                            # Update session status
                            current_session = db.query(ActiveSession).filter(
                                ActiveSession.id == session_id
                            ).first()
                            if current_session:
                                current_session.status = SessionStatus.PAUSED
                                db.commit()
        
        # Don't send completion message if stopped
        if stopped:
            logger.info(f"Agent stopped for session {session_id}")
            return
        
        # Check if visual preview exists in final state
        final_session = db.query(ActiveSession).filter(
            ActiveSession.id == session_id
        ).first()
        
        # Note: visual_preview would need to be stored in session or retrieved differently
        # For now, we'll skip this part as it requires more refactoring
        
    except Exception as e:
        logger.error(f"Agent error: {e}")
        if ptb_application and not stopped:
            await ptb_application.bot.send_message(
                chat_id=chat_id,
                text=f"❌ Error running agent: {str(e)}"
            )
    finally:
        db.close()


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle regular messages (non-commands).
    Routes to agent or handles user registration.
    """
    telegram_id = str(update.effective_user.id)
    message_text = update.message.text
    
    from database import SessionLocal
    db = SessionLocal()
    
    try:
        # Check if user exists
        user = db.query(User).filter(User.telegram_id == telegram_id).first()
        
        # If user doesn't exist OR exists but has no credentials, treat as token registration
        if not user or not user.github_pat:
            from encryption import encrypt_token
            
            if not user:
                # Create new user
                new_user = User(
                    telegram_id=telegram_id,
                    github_pat=encrypt_token(message_text)
                )
                db.add(new_user)
                db.commit()
                db.refresh(new_user)
                
                await update.message.reply_text(
                    "✅ Great! I've saved your GitHub token.\n\n"
                    "Now, let me fetch your repositories...\n"
                    "Use /repos to select which repository to work on!"
                )
            else:
                # Update existing user's credentials
                user.github_pat = encrypt_token(message_text)
                db.commit()
                
                await update.message.reply_text(
                    "✅ Great! I've updated your GitHub token.\n\n"
                    "Use /repos to select a repository to work on."
                )
            return
        
        # Check for active session
        session = db.query(ActiveSession).filter(
            ActiveSession.user_id == user.id
        ).order_by(ActiveSession.created_at.desc()).first()
        
        if session and session.status == SessionStatus.PAUSED:
            # This is a review response
            if "approve" in message_text.lower() or "reject" in message_text.lower():
                session.status = SessionStatus.CODING
                db.commit()
                
                # Decrypt PAT for agent
                try:
                    pat = decrypt_token(user.github_pat)
                except Exception as e:
                    logger.error(f"Failed to decrypt token: {e}")
                    await update.message.reply_text("❌ Error decrypting token. Please re-login.")
                    return

                action = "Approving" if "approve" in message_text.lower() else "Rejecting"
                await update.message.reply_text(f"🔄 {action}. resuming agent...")

                # Run agent in background
                asyncio.create_task(
                    run_agent_background(
                        user_id=user.id,
                        session_id=session.id,
                        message=message_text,
                        chat_id=update.effective_chat.id,
                        github_pat=pat,
                        repo_url=session.repo_url
                    )
                )
            else:
                await update.message.reply_text(
                    "Please respond with 'approve' or 'reject: <reason>'"
                )
        else:
            # Check if repository is selected before starting task
            session = db.query(ActiveSession).filter(
                ActiveSession.user_id == user.id
            ).order_by(ActiveSession.created_at.desc()).first()
            
            if not session or not session.repo_url:
                # No repo selected - prompt user to select one
                try:
                    pat = decrypt_token(user.github_pat)
                except Exception as e:
                    # Decryption failed - likely encryption key changed
                    logger.error(f"Failed to decrypt token: {e}")
                    await update.message.reply_text(
                        "❌ Failed to decrypt your GitHub token.\n\n"
                        "This usually happens when the encryption key changes.\n\n"
                        "Please use /logout and then /start to re-register your token."
                    )
                    return
                
                repos = await fetch_user_repos(pat, limit=10)
                
                if repos is None:
                    await update.message.reply_text(
                        "❌ Failed to fetch repositories. Please check your GitHub token with /logout and /start."
                    )
                    return
                
                if not repos:
                    await update.message.reply_text(
                        "⚠️ No repositories found. Please create a repository on GitHub first."
                    )
                    return
                
                # Create inline keyboard with repo buttons
                keyboard = []
                for repo in repos:
                    button_text = f"📦 {repo['name']}"
                    # Use full_name to stay under 64 byte limit
                    callback_data = f"set_repo:{repo['full_name']}"
                    keyboard.append([InlineKeyboardButton(button_text, callback_data=callback_data)])
                
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await update.message.reply_text(
                    "📚 **Please select a repository first:**\n\n"
                    "Choose which repository I should work on:",
                    reply_markup=reply_markup
                )
                return
            
            # New coding task
            # New coding task
            if session.status == SessionStatus.IDLE:
                # Reuse IDLE session (which holds the repo_url)
                session.status = SessionStatus.PLANNING
                db.commit()
            elif session.status == SessionStatus.STOPPED:
                # Create session copying repo_url from previous one if available
                new_session = ActiveSession(
                    user_id=user.id,
                    status=SessionStatus.PLANNING,
                    repo_url=session.repo_url # Copy repo selection
                )
                db.add(new_session)
                db.commit()
                db.refresh(new_session)
                session = new_session
            
            # Decrypt PAT once here in webhook
            try:
                github_pat = decrypt_token(user.github_pat)
            except Exception as e:
                logger.error(f"Failed to decrypt PAT: {e}")
                await update.message.reply_text(
                    "❌ Failed to decrypt your GitHub token.\n\n"
                    "Please use /logout and then /start to re-register."
                )
                return
            
            # Run agent in background FIRST (so timeouts don't block it)
            asyncio.create_task(
                run_agent_background(
                    user.id,
                    session.id,
                    message_text,
                    update.effective_chat.id,
                    github_pat,  # Pass decrypted PAT
                    session.repo_url  # Pass repo URL
                )
            )
            
            try:
                await update.message.reply_text(
                    "🚀 Starting agent...\n\n"
                    "I'll work on this task and get back to you!"
                )
            except Exception as e:
                logger.warning(f"Failed to send confirmation message: {e}")
            
    finally:
        db.close()


async def stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle /stop command - Emergency kill switch.
    Immediately halts the agent and closes the sandbox.
    """
    telegram_id = str(update.effective_user.id)
    
    from database import SessionLocal
    db = SessionLocal()
    
    try:
        user = db.query(User).filter(User.telegram_id == telegram_id).first()
        if not user:
            await update.message.reply_text("❌ User not found.")
            return
        
        # Find active session
        session = db.query(ActiveSession).filter(
            ActiveSession.user_id == user.id,
            ActiveSession.status.in_([SessionStatus.PLANNING, SessionStatus.CODING, SessionStatus.PAUSED])
        ).first()
        
        if not session:
            await update.message.reply_text("⚠️ No active session to stop.")
            return
        
        # Mark session as STOPPED
        session.status = SessionStatus.STOPPED
        db.commit()
        
        # Close sandbox if it exists
        if session.e2b_sandbox_id:
            try:
                close_sandbox(session.id)
                await update.message.reply_text(
                    "🛑 **Emergency Stop Activated**\n\n"
                    "✅ Agent halted\n"
                    "✅ Sandbox closed\n"
                    "✅ Session marked as stopped"
                )
            except Exception as e:
                logger.error(f"Error closing sandbox: {e}")
                await update.message.reply_text(
                    "🛑 **Emergency Stop Activated**\n\n"
                    "✅ Agent halted\n"
                    f"⚠️ Sandbox cleanup error: {str(e)}\n"
                    "✅ Session marked as stopped"
                )
        else:
            await update.message.reply_text(
                "🛑 **Emergency Stop Activated**\n\n"
                "✅ Agent halted\n"
                "✅ Session marked as stopped"
            )
    finally:
        db.close()


async def logout_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle /logout command - Wipe credentials from database.
    User will need to re-register next time.
    """
    telegram_id = str(update.effective_user.id)
    
    from database import SessionLocal
    db = SessionLocal()
    
    try:
        user = db.query(User).filter(User.telegram_id == telegram_id).first()
        if not user:
            await update.message.reply_text("❌ User not found.")
            return
        
        # Delete credentials
        success = delete_user_credentials(user.id, db)
        
        if success:
            await update.message.reply_text(
                "🔐 **Credentials Wiped**\n\n"
                "✅ GitHub token removed\n"
                "✅ Gemini key removed\n\n"
                "You will need to re-register next time you use /start"
            )
        else:
            await update.message.reply_text("❌ Failed to wipe credentials.")
    finally:
        db.close()


async def new_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start a fresh session by clearing current context."""
    telegram_id = str(update.effective_user.id)
    from database import SessionLocal
    db = SessionLocal()
    
    try:
        user = db.query(User).filter(User.telegram_id == telegram_id).first()
        if not user:
            await update.message.reply_text("❌ User not found.")
            return
            
        # Find active session
        session = db.query(ActiveSession).filter(
            ActiveSession.user_id == user.id,
            ActiveSession.status.in_([SessionStatus.PLANNING, SessionStatus.CODING, SessionStatus.PAUSED])
        ).first()
        
        if session:
            # Mark as stopped
            session.status = SessionStatus.STOPPED
            db.commit()
            
            # Close sandbox
            if session.e2b_sandbox_id:
                try:
                    close_sandbox(session.id)
                except Exception as e:
                    logger.error(f"Error closing sandbox during /new: {e}")
        
        await update.message.reply_text(
            "✨ *Context Cleared!* ✨\n\n"
            "Ready for a new task.\n"
            "Use `/repos` to select a repository and start fresh.",
            parse_mode="Markdown"
        )
    finally:
        db.close()


async def initialize_bot():
    """Initialize the Telegram bot application."""
    global ptb_application
    
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        logger.warning("TELEGRAM_BOT_TOKEN not set. Bot will not function.")
        return
    
    # Create application
    ptb_application = Application.builder().token(token).build()
    
    # Add handlers
    ptb_application.add_handler(CommandHandler("start", start_command))
    ptb_application.add_handler(CommandHandler("help", help_command))
    ptb_application.add_handler(CommandHandler("new", new_command))
    ptb_application.add_handler(CommandHandler("repos", repos_command))
    ptb_application.add_handler(CommandHandler("files", files_command))
    ptb_application.add_handler(CommandHandler("stop", stop_command))
    ptb_application.add_handler(CommandHandler("logout", logout_command))
    ptb_application.add_handler(CallbackQueryHandler(callback_query_handler))
    ptb_application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    
    # Initialize and start
    await ptb_application.initialize()
    await ptb_application.start()
    
    logger.info("✅ Telegram bot initialized and started")


async def shutdown_bot():
    """Shutdown the Telegram bot application."""
    global ptb_application
    
    if ptb_application:
        await ptb_application.stop()
        logger.info("🔒 Telegram bot stopped")


@router.post("/telegram")
async def telegram_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Handle incoming Telegram webhook updates.
    
    Receives JSON payload, converts to Update, and processes it.
    """
    try:
        # Get JSON payload
        data = await request.json()
        logger.info(f"Received webhook: {data}")
        
        if not ptb_application:
            return {"error": "Bot not initialized"}
        
        # Convert to Update object
        update = Update.de_json(data, ptb_application.bot)
        
        # Process update
        await ptb_application.process_update(update)
        
        return {"status": "ok"}
        
    except Exception as e:
        logger.error(f"Webhook error: {e}")
        return {"error": str(e)}


@router.get("/health")
async def webhook_health():
    """Health check for webhook."""
    return {
        "status": "healthy",
        "bot_initialized": ptb_application is not None
    }
