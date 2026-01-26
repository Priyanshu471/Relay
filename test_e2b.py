"""Test E2B sandbox connection and tool execution."""
import os
import sys
from dotenv import load_dotenv

load_dotenv()

# Test 1: Check E2B API key
print("=" * 50)
print("TEST 1: E2B API Key Check")
print("=" * 50)

e2b_key = os.getenv("E2B_API_KEY")
if e2b_key:
    print(f"✅ E2B_API_KEY found: {e2b_key[:10]}...")
else:
    print("❌ E2B_API_KEY not found in environment!")
    sys.exit(1)

# Test 2: Import E2B
print("\n" + "=" * 50)
print("TEST 2: E2B Import")
print("=" * 50)

try:
    from e2b_code_interpreter import Sandbox
    print("✅ E2B library imported successfully")
except ImportError as e:
    print(f"❌ Failed to import E2B: {e}")
    sys.exit(1)

# Test 3: Create Sandbox
print("\n" + "=" * 50)
print("TEST 3: Create E2B Sandbox")
print("=" * 50)

try:
    sandbox = Sandbox.create(api_key=e2b_key)
    print(f"✅ Sandbox created successfully!")
    print(f"   Sandbox ID: {sandbox.sandbox_id}")
    
    # Test 4: Run command
    print("\n" + "=" * 50)
    print("TEST 4: Run Command in Sandbox")
    print("=" * 50)
    
    result = sandbox.commands.run("echo 'Hello from E2B!'")
    print(f"✅ Command executed successfully!")
    print(f"   Output: {result.stdout.strip()}")
    print(f"   Exit code: {result.exit_code}")
    
    # Test 5: Write and read file
    print("\n" + "=" * 50)
    print("TEST 5: File Operations")
    print("=" * 50)
    
    test_content = "Test file from E2B test"
    sandbox.filesystem.write("/tmp/test.txt", test_content)
    print("✅ File written successfully")
    
    read_content = sandbox.filesystem.read("/tmp/test.txt")
    print(f"✅ File read successfully: {read_content}")
    
    # Close sandbox
    print("\n" + "=" * 50)
    print("TEST 6: Close Sandbox")
    print("=" * 50)
    
    sandbox.close()
    print("✅ Sandbox closed successfully")
    
    print("\n" + "=" * 50)
    print("🎉 ALL TESTS PASSED!")
    print("=" * 50)
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
