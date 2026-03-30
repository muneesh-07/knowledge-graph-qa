"""
Setup Verification
==================
Run this BEFORE starting any pipeline work.

    python scripts/verify_setup.py

Checks:
    [1] Python 3.12+
    [2] All required packages importable
    [3] Neo4j Desktop reachable (make sure your DBMS is Started)
    [4] Ollama server running with llama3.1 available
    [5] Ollama inference working
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def check(label: str, fn):
    try:
        result = fn()
        print(f"  ✓  {label}" + (f"  →  {result}" if result else ""))
        return True
    except Exception as e:
        print(f"  ✗  {label}")
        print(f"       Error: {e}")
        return False


def main():
    print("\n" + "="*50)
    print("  Knowledge Graph Q&A — Setup Verification")
    print("="*50 + "\n")

    passed = 0
    total  = 0

    # 1. Python version
    total += 1
    if check("Python 3.12+", lambda: (
        f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        if sys.version_info >= (3, 12)
        else (_ for _ in ()).throw(RuntimeError("Need Python 3.12. Use: python3.12 -m venv venv"))
    )):
        passed += 1

    # 2. Package imports
    packages = [
        ("neo4j",                 "neo4j"),
        ("ollama",                "ollama"),
        ("pydantic",              "pydantic"),
        ("fastapi",               "fastapi"),
        ("sentence_transformers", "sentence-transformers"),
        ("datasets",              "datasets"),
        ("dotenv",                "python-dotenv"),
        ("sklearn",               "scikit-learn"),
    ]

    for import_name, pkg_name in packages:
        total += 1
        if check(f"import {import_name}", lambda n=import_name: __import__(n) and None):
            passed += 1

    # 3. .env file
    total += 1
    if check(".env file present", lambda: os.path.exists(".env") or (_ for _ in ()).throw(FileNotFoundError("Create .env from the setup guide"))):
        passed += 1

    # 4. Neo4j connection
    total += 1
    def test_neo4j():
        from dotenv import load_dotenv
        load_dotenv()
        from neo4j import GraphDatabase
        uri      = os.getenv("NEO4J_URI",     "bolt://localhost:7687")
        user     = os.getenv("NEO4J_USER",    "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "KGpassword123")
        driver   = GraphDatabase.driver(uri, auth=(user, password))
        driver.verify_connectivity()
        driver.close()
        return f"bolt://localhost:7687 — connected"

    if check("Neo4j Desktop reachable", test_neo4j):
        passed += 1
    else:
        print("       → Open Neo4j Desktop → Start your DBMS → re-run this script")

    # 5. Ollama running
    total += 1
    def test_ollama_running():
        import ollama
        models     = ollama.list()
        model_list = [m["model"] for m in models.get("models", [])]
        return f"models available: {model_list}"

    if check("Ollama server running", test_ollama_running):
        passed += 1
    else:
        print("       → Run: ollama serve  (in a separate terminal)")

    # 6. llama3.1 available
    total += 1
    def test_llama():
        import ollama
        models     = ollama.list()
        model_list = [m["model"] for m in models.get("models", [])]
        if not any("llama3.1" in m for m in model_list):
            raise RuntimeError("Run: ollama pull llama3.1")
        return "llama3.1 ready"

    if check("llama3.1 model available", test_llama):
        passed += 1

    # 7. Ollama inference
    total += 1
    def test_inference():
        import ollama
        res = ollama.chat(
            model="llama3.1",
            messages=[{"role": "user", "content": "Reply with only the word: READY"}],
            options={"temperature": 0},
        )
        reply = res.message.content.strip()
        return f'model replied: "{reply[:30]}"'

    if check("Ollama inference working", test_inference):
        passed += 1

    # Summary
    print(f"\n{'='*50}")
    if passed == total:
        print(f"  All {total} checks passed. You are ready to build!")
        print(f"\n  Next step:")
        print(f"    python scripts/download_dataset.py")
    else:
        print(f"  {passed}/{total} checks passed. Fix the ✗ items above.")
    print("="*50 + "\n")


if __name__ == "__main__":
    main()
