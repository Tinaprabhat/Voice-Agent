"""
System Check Script for Voice AI Agent.
Run this BEFORE starting the app to verify everything is ready.
Usage: python setup_check.py
"""

import sys
import os
import subprocess
import shutil


def print_header(text):
    print(f"\n{'='*50}")
    print(f"  {text}")
    print(f"{'='*50}")


def check_python():
    """Check Python version and path."""
    print_header("PYTHON ENVIRONMENT")
    print(f"  Python path  : {sys.executable}")
    print(f"  Python version: {sys.version}")
    print(f"  Working dir  : {os.getcwd()}")
    
    major, minor = sys.version_info[:2]
    if major == 3 and minor >= 9:
        print("  ✅ Python 3.9+ detected")
        return True
    else:
        print("  ❌ Python 3.9+ required")
        return False


def check_packages():
    """Check required Python packages."""
    print_header("PYTHON PACKAGES")
    
    required = {
        "streamlit": "streamlit",
        "requests": "requests",
        "dotenv": "python-dotenv",
    }
    
    all_ok = True
    for import_name, pip_name in required.items():
        try:
            __import__(import_name)
            print(f"  ✅ {pip_name}")
        except ImportError:
            print(f"  ❌ {pip_name} — install with: pip install {pip_name}")
            all_ok = False
    
    return all_ok


def check_env_file():
    """Check .env file exists and has required keys."""
    print_header(".ENV CONFIGURATION")
    
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    
    if not os.path.exists(env_path):
        print("  ❌ .env file not found!")
        print("  Create .env with: GROQ_API_KEY=your_key_here")
        return False
    
    with open(env_path, "r") as f:
        content = f.read()
    
    if "GROQ_API_KEY" not in content or "your_groq_api_key_here" in content:
        print("  ⚠️  GROQ_API_KEY not set in .env")
        print("  Get a free key at: https://console.groq.com/keys")
        return False
    else:
        print("  ✅ GROQ_API_KEY is set")
    
    return True


def check_ollama():
    """Check if Ollama is installed and running."""
    print_header("OLLAMA (LLM)")
    
    # Check if ollama is installed
    ollama_path = shutil.which("ollama")
    if not ollama_path:
        print("  ❌ Ollama not found in PATH")
        print("  Install from: https://ollama.ai/download")
        return False
    else:
        print(f"  ✅ Ollama found at: {ollama_path}")
    
    # Check if ollama is running
    import requests
    try:
        resp = requests.get("http://localhost:11434/api/tags", timeout=5)
        if resp.status_code == 200:
            print("  ✅ Ollama is running")
            
            # Check if phi3 model is available
            models = resp.json().get("models", [])
            model_names = [m.get("name", "") for m in models]
            
            phi3_found = any("phi3" in name or "phi-3" in name for name in model_names)
            
            if phi3_found:
                print("  ✅ Phi-3 model is available")
            else:
                print("  ⚠️  Phi-3 model not found")
                print("  Pull it with: ollama pull phi3")
                print(f"  Available models: {', '.join(model_names) if model_names else 'none'}")
                return False
            
            return True
        else:
            print("  ⚠️  Ollama responded but with unexpected status")
            return False
    except requests.exceptions.ConnectionError:
        print("  ❌ Ollama is NOT running")
        print("  Start it with: ollama serve")
        return False
    except Exception as e:
        print(f"  ❌ Error checking Ollama: {e}")
        return False


def check_output_dir():
    """Verify output directory exists."""
    print_header("OUTPUT DIRECTORY")
    
    output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
    
    if os.path.exists(output_dir):
        print(f"  ✅ output/ directory exists")
    else:
        os.makedirs(output_dir, exist_ok=True)
        print(f"  ✅ output/ directory created")
    
    return True


def check_system_info():
    """Display system info for debugging."""
    print_header("SYSTEM INFO")
    
    import platform
    print(f"  OS       : {platform.system()} {platform.release()}")
    print(f"  Machine  : {platform.machine()}")
    print(f"  Processor: {platform.processor()}")
    
    # RAM check (cross-platform)
    try:
        if sys.platform == "win32":
            import ctypes
            kernel32 = ctypes.windll.kernel32
            c_ulong = ctypes.c_ulong
            class MEMORYSTATUS(ctypes.Structure):
                _fields_ = [
                    ('dwLength', c_ulong),
                    ('dwMemoryLoad', c_ulong),
                    ('dwTotalPhys', c_ulong),
                    ('dwAvailPhys', c_ulong),
                    ('dwTotalPageFile', c_ulong),
                    ('dwAvailPageFile', c_ulong),
                    ('dwTotalVirtual', c_ulong),
                    ('dwAvailVirtual', c_ulong),
                ]
            memstatus = MEMORYSTATUS()
            memstatus.dwLength = ctypes.sizeof(MEMORYSTATUS)
            kernel32.GlobalMemoryStatus(ctypes.byref(memstatus))
            total_ram_gb = memstatus.dwTotalPhys / (1024**3)
            print(f"  RAM      : {total_ram_gb:.1f} GB")
        else:
            import resource
            # Fallback for non-Windows
            print("  RAM      : check manually with 'free -h'")
    except Exception:
        print("  RAM      : could not detect")
    
    print(f"  GPU      : Not required (CPU-only setup)")


def main():
    print("\n🔍 Voice AI Agent — System Check")
    print("=" * 50)
    
    results = []
    
    results.append(("Python", check_python()))
    results.append(("Packages", check_packages()))
    results.append(("Environment", check_env_file()))
    results.append(("Ollama", check_ollama()))
    results.append(("Output Dir", check_output_dir()))
    check_system_info()
    
    # Summary
    print_header("SUMMARY")
    all_pass = True
    for name, passed in results:
        icon = "✅" if passed else "❌"
        print(f"  {icon} {name}")
        if not passed:
            all_pass = False
    
    print()
    if all_pass:
        print("  🎉 All checks passed! Run the app with:")
        print("     streamlit run app.py")
    else:
        print("  ⚠️  Some checks failed. Fix the issues above and re-run.")
        print("     python setup_check.py")
    print()


if __name__ == "__main__":
    main()
