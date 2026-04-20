import ast
import os
import sys
from openai import OpenAI

from groq import Groq

def extract_functions(filepath):
    """
    Parses a Python file and extracts the raw source code of every function.
    """
    try:
        with open(filepath, 'r') as file:
            source = file.read()
    except FileNotFoundError:
        print(f"Error: The file {filepath} was not found.")
        sys.exit(1)
        
    tree = ast.parse(source)
    functions = []
    
    # Walk the syntax tree looking for function definitions
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            # Extract the exact string of code for this function
            func_source = ast.get_source_segment(source, node)
            if func_source:
                functions.append((node.name, func_source))
                
    return functions

def generate_test_case(client, func_name, func_source):
    """
    Calls the Grok API to generate a unit test for a given function.
    """
    prompt = f"""
    You are an expert Python developer. Write a comprehensive pytest unit test for the following function.
    Include edge cases, standard usage, and necessary mock objects if applicable.
    
    Only return the raw Python code for the tests. Do not include markdown blocks (like ```python) or any conversational text.

    Function Name: {func_name}
    Code:
    {func_source}
    """
    
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile", # You can switch this to grok-4.20-reasoning if you have access
            messages=[
                {"role": "system", "content": "You are a strict, code-only output system."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1 # Low temperature for logical, predictable code generation
        )
        
        test_code = response.choices[0].message.content.strip()
        
        # Failsafe: Strip markdown formatting if Grok includes it anyway
        if test_code.startswith("```python"):
            test_code = test_code[9:]
        if test_code.startswith("```"):
            test_code = test_code[3:]
        if test_code.endswith("```"):
            test_code = test_code[:-3]
            
        return test_code.strip()
        
    except Exception as e:
        print(f"\nError calling Grok API for {func_name}: {str(e)}")
        return f"# Failed to generate tests for {func_name} due to API error."

def main():
    if len(sys.argv) < 3:
        print("Usage: python test_generator.py <source_file.py> <test_output_file.py>")
        return

    source_file = sys.argv[1]
    test_file = sys.argv[2]
    
    # Initialize the Grok Client via the OpenAI SDK
    api_key = os.getenv("XAI_API_KEY")
    if not api_key:
        print("Error: XAI_API_KEY environment variable is not set.")
        return

    client = Groq(api_key=MY_GROQ_API_KEY) 

    
    functions = extract_functions(source_file)
    if not functions:
        print("No functions found in the source file.")
        return
        
    # Write initial imports if creating a new test file
    if not os.path.exists(test_file):
        with open(test_file, 'w') as f:
            f.write("import pytest\n")
            # Assume the test file will need to import the functions from the source file
            module_name = os.path.splitext(os.path.basename(source_file))[0]
            f.write(f"from {module_name} import *\n\n")

    print(f"Found {len(functions)} functions in {source_file}. Generating tests...")

    # Open file in append mode to sequentially add tests
    with open(test_file, 'a') as f:
        for func_name, func_source in functions:
            print(f"-> Generating tests for: {func_name}...")
            test_code = generate_test_case(client, func_name, func_source)
            
            f.write(f"\n# --- Tests for {func_name} ---\n")
            f.write(test_code)
            f.write("\n\n")
            
    print(f"\nSuccess! All test cases appended to {test_file}")

if __name__ == "__main__":
    main()