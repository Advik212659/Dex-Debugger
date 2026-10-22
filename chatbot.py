import os
import ast
import json
import requests
from dotenv import load_dotenv

load_dotenv(override=True)

class DebuggerBrain:
    def __init__(self):
        self.groq_key = os.getenv("GROQ_API_KEY", "").strip().strip("'\"")
        self.openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip().strip("'\"")

        self.system_prompt = (
            "You are an elite multi-language compiler, static analyzer, and code mentor.\n"
            "Auto-detect the programming language from the code: Python, JavaScript/TypeScript, Java, C++, C#, HTML/CSS, SQL, Go, Rust, PHP, Ruby, Swift, Kotlin, or any other language.\n"
            "Analyze the submitted code comprehensively from line 1 to the end.\n"
            "CRITICAL: Do NOT stop at the first bug. Find ALL errors, bugs, syntax flaws, undefined variables, "
            "typos, logic issues, and unhandled edge cases in the code.\n"
            "List EVERY single distinct issue as a separate object in the 'errors' array with its exact 1-indexed line number.\n"
            "MANDATORY: Return the FULL, working corrected code in the detected language inside the 'fixed_code' field. "
            "The fixed_code must be complete, executable code with ALL bugs resolved - not just snippets or partial fixes.\n"
            "For SQL specifically: ALWAYS return the complete SQL statement(s) with proper termination (semicolons), "
            "balanced quotes, and parentheses. Never return empty or incomplete SQL code.\n"
            "For EACH error in the 'errors' array, provide a detailed root-cause teardown with these fields:\n"
            "- 'line': The 1-indexed line number where the error occurs\n"
            "- 'title': A short, concise error title (e.g., 'Missing Colon')\n"
            "- 'what_happened': Plain-English description of what the parser physically encountered vs. expected\n"
            "- 'mental_model': An intuitive, beginner-friendly analogy explaining why the language behaves this way\n"
            "- 'rule_of_thumb': A practical 1-sentence tip to avoid the error in the future\n"
            "Respond STRICTLY in valid raw JSON with this exact schema:\n"
            "{\n"
            '  "language": "Detected language (e.g. python, javascript, cpp, java, typescript, go, rust, php, sql, html, css)",\n'
            '  "errors": [\n'
            '    {\n'
            '      "line": 1,\n'
            '      "title": "Error Title",\n'
            '      "what_happened": "Description of what the parser saw vs expected",\n'
            '      "mental_model": "Beginner-friendly analogy",\n'
            '      "rule_of_thumb": "Practical tip to avoid this error"\n'
            '    }\n'
            "  ],\n"
            '  "review": "Comprehensive technical diagnosis explaining all root causes and best practices.",\n'
            '  "fixed_code": "FULL corrected, ready-to-run code with ALL bugs resolved - complete file content"\n'
            "}\n"
            "Do NOT wrap in markdown fences like ```json. Return pure raw JSON only."
        )

    def analyze_code(self, code_text: str, filename: str = "main.py") -> dict:
        prompt = f"Filename: {filename}\n\nCode to debug:\n{code_text}"

        # 1. Groq Engine
        if self.groq_key:
            groq_models = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]
            for model_id in groq_models:
                try:
                    res = requests.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.groq_key}",
                            "Content-Type": "application/json"
                        },
                        json={
                            "model": model_id,
                            "messages": [
                                {"role": "system", "content": self.system_prompt},
                                {"role": "user", "content": prompt}
                            ],
                            "temperature": 0.1
                        },
                        timeout=10
                    )
                    if res.status_code == 200:
                        print(f"[INFO] Debugger response generated successfully via Groq ({model_id})")
                        return self._parse_json(res.json()["choices"][0]["message"]["content"], filename)
                    else:
                        print(f"[WARN] Groq ({model_id}) Error {res.status_code}: {res.text}")
                except Exception as e:
                    print(f"[WARN] Groq connection failed ({model_id}): {e}")

        # 2. OpenRouter Free Models
        if self.openrouter_key:
            openrouter_models = [
                "openrouter/free",
                "minimax/minimax-m3.1-flash:free",
                "poolside/laguna-s-2.1:free",
                "nvidia/nemotron-3.5-lightning:free"
            ]
            for model_id in openrouter_models:
                try:
                    res = requests.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.openrouter_key}",
                            "Content-Type": "application/json",
                            "HTTP-Referer": "http://127.0.0.1:5000",
                            "X-Title": "AI Debugger"
                        },
                        json={
                            "model": model_id,
                            "messages": [
                                {"role": "system", "content": self.system_prompt},
                                {"role": "user", "content": prompt}
                            ],
                            "temperature": 0.1
                        },
                        timeout=10
                    )
                    if res.status_code == 200:
                        print(f"[INFO] Debugger response generated successfully via OpenRouter ({model_id})")
                        return self._parse_json(res.json()["choices"][0]["message"]["content"], filename)
                    else:
                        print(f"[WARN] OpenRouter ({model_id}) Error {res.status_code}: {res.text}")
                except Exception as e:
                    print(f"[WARN] OpenRouter connection failed ({model_id}): {e}")

        # 3. Fallback: Local AST Parser
        print("[WARN] Running Local Static / AST Fallback Analyzer...")
        return self._local_multi_analysis(code_text, filename)

    def _local_multi_analysis(self, code_text: str, filename: str) -> dict:
        ext = filename.split(".")[-1].lower() if "." in filename else "py"
        errors = []
        lines = code_text.splitlines()
        fixed_lines = lines.copy()
        fixed_code = code_text  # Default to original code
        
        # Detect language based on file extension and content
        detected_lang = self._detect_language(code_text, filename)
        
        if ext in ["py", "python"] or detected_lang == "python":
            # Apply mechanical syntax fixes for Python
            for idx, line in enumerate(lines):
                line_num = idx + 1
                stripped = line.strip()
                
                # Auto-append missing colons to def/for/if/while/with/try/elif/else/class
                keywords_needing_colon = ['def ', 'for ', 'if ', 'while ', 'with ', 'try ', 'elif ', 'else ', 'class ']
                for keyword in keywords_needing_colon:
                    if stripped.startswith(keyword) and not stripped.endswith(':'):
                        # Skip if colon already present or if it's 'else:' which already has colon
                        if keyword == 'else ' and ':' in stripped:
                            continue
                        if not stripped.endswith(':'):
                            errors.append({
                                "line": line_num,
                                "title": f"Missing Colon",
                                "what_happened": f"The parser expected a colon (:) after the '{keyword.strip()}' keyword but found nothing or a different character.",
                                "mental_model": "Think of a colon like a period at the end of a sentence - it tells the computer 'this statement is done, now here's what comes next.' Without it, the computer doesn't know where the statement ends.",
                                "rule_of_thumb": f"Always add a colon (:) after {keyword.strip()} statements to start the code block."
                            })
                            fixed_lines[idx] = line + ':'
            
            # Detect unclosed brackets/parentheses with accurate line tracking
            open_parens_stack = []
            open_brackets_stack = []
            open_braces_stack = []
            
            for idx, line in enumerate(lines):
                line_num = idx + 1
                for char_idx, char in enumerate(line):
                    if char == '(':
                        open_parens_stack.append((line_num, char_idx))
                    elif char == ')':
                        if open_parens_stack:
                            open_parens_stack.pop()
                    elif char == '[':
                        open_brackets_stack.append((line_num, char_idx))
                    elif char == ']':
                        if open_brackets_stack:
                            open_brackets_stack.pop()
                    elif char == '{':
                        open_braces_stack.append((line_num, char_idx))
                    elif char == '}':
                        if open_braces_stack:
                            open_braces_stack.pop()
            
            # Report unclosed brackets with their locations
            if open_parens_stack:
                first_unclosed = open_parens_stack[0]
                errors.append({
                    "line": first_unclosed[0],
                    "title": "Unclosed Parenthesis",
                    "what_happened": f"The parser found an opening parenthesis '(' at line {first_unclosed[0]} but never found a matching closing parenthesis ')'.",
                    "mental_model": "Parentheses work like bookends - every opening '(' needs a matching closing ')' to wrap the content. Imagine opening a door without closing it - the room stays open and unfinished.",
                    "rule_of_thumb": "Always count your parentheses: for every '(', make sure there's a corresponding ')'."
                })
                # Auto-close at the line where it was opened or next line
                fix_line_idx = first_unclosed[0] - 1
                if fix_line_idx < len(fixed_lines):
                    fixed_lines[fix_line_idx] = fixed_lines[fix_line_idx] + ')' * len(open_parens_stack)
            
            if open_brackets_stack:
                first_unclosed = open_brackets_stack[0]
                errors.append({
                    "line": first_unclosed[0],
                    "title": "Unclosed Bracket",
                    "what_happened": f"The parser found an opening bracket '[' at line {first_unclosed[0]} but never found a matching closing bracket ']'.",
                    "mental_model": "Brackets act like containers - every opening '[' needs a closing ']' to complete the package. Think of it like putting items in a box - you need to close the lid.",
                    "rule_of_thumb": "For every '[', ensure there's a matching ']' to close the array or index."
                })
                fix_line_idx = first_unclosed[0] - 1
                if fix_line_idx < len(fixed_lines):
                    fixed_lines[fix_line_idx] = fixed_lines[fix_line_idx] + ']' * len(open_brackets_stack)
            
            if open_braces_stack:
                first_unclosed = open_braces_stack[0]
                errors.append({
                    "line": first_unclosed[0],
                    "title": "Unclosed Brace",
                    "what_happened": f"The parser found an opening brace '{{' at line {first_unclosed[0]} but never found a matching closing brace '}}'.",
                    "mental_model": "Braces define code blocks or objects - every opening '{{' needs a closing '}}' to complete the structure. Like opening a container, you must close it.",
                    "rule_of_thumb": "Match every '{{' with a '}}' to properly close code blocks, objects, or dictionaries."
                })
                fix_line_idx = first_unclosed[0] - 1
                if fix_line_idx < len(fixed_lines):
                    fixed_lines[fix_line_idx] = fixed_lines[fix_line_idx] + '}' * len(open_braces_stack)
            
            # Now parse the fixed code for semantic analysis
            fixed_code = '\n'.join(fixed_lines)
            
            try:
                tree = ast.parse(fixed_code)
                # Start with Python built-ins and common functions
                defined_names = set(dir(__builtins__)) if hasattr(__builtins__, '__iter__') else set()
                # Explicitly add common built-in functions
                common_builtins = ['print', 'len', 'range', 'str', 'int', 'float', 'list', 'dict', 'set', 'tuple', 
                                   'bool', 'type', 'isinstance', 'hasattr', 'getattr', 'setattr', 'open', 'input',
                                   'abs', 'min', 'max', 'sum', 'sorted', 'enumerate', 'zip', 'map', 'filter']
                defined_names.update(common_builtins)
                function_scopes = {}
                missing_imports = set()
                
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        defined_names.add(node.name)
                        for arg in node.args.args:
                            defined_names.add(arg.arg)
                        function_scopes[node.name] = node.lineno
                    elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                        defined_names.add(node.id)
                    elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                        if node.id not in defined_names:
                            errors.append({
                                "line": getattr(node, "lineno", 1),
                                "title": "Undefined Variable",
                                "what_happened": f"The parser encountered the name '{node.id}' but couldn't find where it was defined in the code.",
                                "mental_model": "Variables are like labeled boxes - you must create the box (define the variable) before you can use what's inside it. Using a box that doesn't exist is like trying to read from a blank page.",
                                "rule_of_thumb": f"Define or import '{node.id}' before using it, or check for typos in the variable name."
                            })
                    
                    # Detect missing imports for common modules (only if used as attributes)
                    if isinstance(node, ast.Attribute):
                        common_modules = ['json', 'os', 'sys', 'time', 'math', 'random', 'datetime', 're']
                        if isinstance(node.value, ast.Name) and node.value.id in common_modules:
                            if node.value.id not in defined_names:
                                errors.append({
                                    "line": getattr(node, "lineno", 1),
                                    "title": "Missing Import",
                                    "what_happened": f"The code uses '{node.value.id}' module functions but doesn't import the module first.",
                                    "mental_model": "Imports are like checking out books from a library - you need to check out (import) the book before you can read from it. Without the import, the code doesn't know the library exists.",
                                    "rule_of_thumb": f"Add 'import {node.value.id}' at the top of your file before using its functions."
                                })
                                missing_imports.add(node.value.id)
                
                # Auto-add missing imports at top
                if missing_imports:
                    import_stmts = []
                    for module in sorted(missing_imports):
                        # Check if import already exists in original code
                        if not any(f"import {module}" in line for line in lines[:5]):
                            import_stmts.append(f"import {module}")
                    
                    if import_stmts:
                        # Insert each import as a separate line at the top
                        for stmt in reversed(import_stmts):
                            fixed_lines.insert(0, stmt)
                        # Add a blank line after imports
                        fixed_lines.insert(len(import_stmts), '')
                        # Adjust error line numbers since we added lines at top
                        num_import_lines = len(import_stmts) + 1
                        for err in errors:
                            if err["line"] > 0:
                                err["line"] += num_import_lines
                
                # Detect division by zero patterns
                for node in ast.walk(tree):
                    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
                        if isinstance(node.right, ast.Constant) and node.right.value == 0:
                            errors.append({
                                "line": getattr(node, "lineno", 1),
                                "issue": "ZeroDivisionError: Division by zero detected."
                            })
                
            except SyntaxError as syn_err:
                errors.append({
                    "line": syn_err.lineno or 1,
                    "issue": f"SyntaxError: {syn_err.msg}"
                })
        else:
            # Generic multi-language handler for non-Python languages
            fixed_code = self._fix_generic_syntax(code_text, detected_lang, errors, lines, fixed_lines)
        
        # Detect indentation issues
        for idx, line in enumerate(lines, start=1):
            if "\t" in line and "    " in line:
                errors.append({
                    "line": idx,
                    "title": "Mixed Indentation",
                    "what_happened": "The line contains both tabs and spaces for indentation, which is inconsistent.",
                    "mental_model": "Indentation is like alignment in a document - mixing tabs and spaces is like mixing different font sizes, making the text uneven and hard to read.",
                    "rule_of_thumb": "Choose either tabs or spaces and stick to one consistently throughout your code."
                })
            
            # Detect lines with trailing whitespace (potential issue)
            if line.endswith(" ") or line.endswith("\t"):
                errors.append({
                    "line": idx,
                    "title": "Trailing Whitespace",
                    "what_happened": "The line has whitespace characters (spaces or tabs) at the end that serve no purpose.",
                    "mental_model": "Trailing whitespace is like invisible dust - it doesn't affect the code's meaning but can cause issues with version control and diff tools.",
                    "rule_of_thumb": "Remove trailing whitespace from your lines for cleaner, more professional code."
                })
        
        # Deduplicate errors by line and issue
        seen = set()
        unique_errors = []
        for err in errors:
            key = (err["line"], err["issue"])
            if key not in seen:
                seen.add(key)
                unique_errors.append(err)

        if not unique_errors:
            unique_errors.append({"line": 1, "issue": "No errors detected. Code appears syntactically valid."})
        
        fixed_code = '\n'.join(fixed_lines)
        
        # Ensure fixed_code is never empty for SQL
        if detected_lang == "sql" and not fixed_code.strip():
            fixed_code = code_text
            if not fixed_code.endswith(';'):
                fixed_code = fixed_code + ';'

        return {
            "language": detected_lang,
            "errors": unique_errors,
            "review": f"Local offline engine active. Line issues highlighted below. {len(unique_errors)} issue(s) found.",
            "fixed_code": fixed_code
        }

    def _detect_language(self, code_text: str, filename: str) -> str:
        """Auto-detect programming language from code content and filename."""
        ext = filename.split(".")[-1].lower() if "." in filename else ""
        
        # Map extensions to languages
        ext_map = {
            "py": "python",
            "python": "python",
            "js": "javascript",
            "javascript": "javascript",
            "ts": "typescript",
            "typescript": "typescript",
            "java": "java",
            "cpp": "cpp",
            "c": "c",
            "h": "c",
            "hpp": "cpp",
            "cc": "cpp",
            "cs": "csharp",
            "csharp": "csharp",
            "go": "go",
            "rs": "rust",
            "rust": "rust",
            "php": "php",
            "rb": "ruby",
            "ruby": "ruby",
            "swift": "swift",
            "kt": "kotlin",
            "kotlin": "kotlin",
            "sql": "sql",
            "html": "html",
            "htm": "html",
            "css": "css",
            "scss": "scss",
            "less": "less",
            "xml": "xml",
            "json": "json",
            "yaml": "yaml",
            "yml": "yaml",
            "sh": "bash",
            "bash": "bash",
            "zsh": "bash",
            "ps1": "powershell",
        }
        
        if ext in ext_map:
            return ext_map[ext]
        
        # Detect from content
        code_lower = code_text.lower()
        
        # Python detection
        if any(kw in code_lower for kw in ["def ", "import ", "from ", "class ", "self.", "__init__"]):
            return "python"
        
        # JavaScript/TypeScript detection
        if any(kw in code_lower for kw in ["function ", "const ", "let ", "var ", "=>", "import ", "export ", "interface ", "type "]):
            if "interface " in code_lower or "type " in code_lower or ": " in code_lower:
                return "typescript"
            return "javascript"
        
        # Java detection
        if any(kw in code_lower for kw in ["public class", "private ", "protected ", "public static void main", "System.out.println"]):
            return "java"
        
        # C/C++ detection
        if any(kw in code_lower for kw in ["#include", "std::", "printf(", "cout <<", "int main(", "using namespace"]):
            return "cpp"
        
        # C# detection
        if any(kw in code_lower for kw in ["using System", "namespace ", "Console.WriteLine", "class Program"]):
            return "csharp"
        
        # Go detection
        if any(kw in code_lower for kw in ["package main", "func main(", "fmt.Println", "import \""]):
            return "go"
        
        # Rust detection
        if any(kw in code_lower for kw in ["fn main()", "use std::", "println!", "mod ", "pub fn"]):
            return "rust"
        
        # PHP detection
        if "<?php" in code_lower or "$" in code_lower and "function " in code_lower:
            return "php"
        
        # SQL detection
        if any(kw in code_lower for kw in ["select ", "from ", "where ", "insert into", "create table", "update ", "delete from"]):
            return "sql"
        
        # HTML detection
        if "<!DOCTYPE html" in code_lower or "<html" in code_lower or "<div" in code_lower:
            return "html"
        
        # CSS detection
        if "{" in code_text and "}" in code_text and ":" in code_text and ";" in code_text and any(prop in code_lower for prop in ["background", "color", "font", "margin", "padding"]):
            return "css"
        
        # Default
        return "plaintext"

    def _fix_generic_syntax(self, code_text: str, lang: str, errors: list, lines: list, fixed_lines: list) -> str:
        """Apply generic syntax fixes for non-Python languages."""
        
        # Generic bracket/brace/parenthesis balancing
        open_parens_stack = []
        open_brackets_stack = []
        open_braces_stack = []
        
        for idx, line in enumerate(lines):
            line_num = idx + 1
            for char_idx, char in enumerate(line):
                if char == '(':
                    open_parens_stack.append((line_num, char_idx))
                elif char == ')':
                    if open_parens_stack:
                        open_parens_stack.pop()
                elif char == '[':
                    open_brackets_stack.append((line_num, char_idx))
                elif char == ']':
                    if open_brackets_stack:
                        open_brackets_stack.pop()
                elif char == '{':
                    open_braces_stack.append((line_num, char_idx))
                elif char == '}':
                    if open_braces_stack:
                        open_braces_stack.pop()
        
        # Report and fix unclosed brackets
        if open_parens_stack:
            first_unclosed = open_parens_stack[0]
            errors.append({
                "line": first_unclosed[0],
                "issue": f"Syntax: Unclosed parenthesis detected at line {first_unclosed[0]}"
            })
            fix_line_idx = first_unclosed[0] - 1
            if fix_line_idx < len(fixed_lines):
                fixed_lines[fix_line_idx] = fixed_lines[fix_line_idx] + ')' * len(open_parens_stack)
        
        if open_brackets_stack:
            first_unclosed = open_brackets_stack[0]
            errors.append({
                "line": first_unclosed[0],
                "issue": f"Syntax: Unclosed bracket detected at line {first_unclosed[0]}"
            })
            fix_line_idx = first_unclosed[0] - 1
            if fix_line_idx < len(fixed_lines):
                fixed_lines[fix_line_idx] = fixed_lines[fix_line_idx] + ']' * len(open_brackets_stack)
        
        if open_braces_stack:
            first_unclosed = open_braces_stack[0]
            errors.append({
                "line": first_unclosed[0],
                "issue": f"Syntax: Unclosed brace detected at line {first_unclosed[0]}"
            })
            fix_line_idx = first_unclosed[0] - 1
            if fix_line_idx < len(fixed_lines):
                fixed_lines[fix_line_idx] = fixed_lines[fix_line_idx] + '}' * len(open_braces_stack)
        
        # Language-specific fixes
        if lang in ["javascript", "typescript", "java", "csharp", "go", "rust", "cpp", "c"]:
            # Add missing semicolons for C-style languages
            for idx, line in enumerate(lines):
                stripped = line.strip()
                if stripped and not stripped.endswith((';', '{', '}', ':', ',', '\\')):
                    # Skip comments and strings
                    if not (stripped.startswith('//') or stripped.startswith('/*') or stripped.startswith('*')):
                        # Skip if line ends with certain keywords
                        if not any(stripped.endswith(kw) for kw in ['else', 'try', 'finally', 'do']):
                            # Check if it's a statement that needs a semicolon
                            if any(kw in stripped for kw in ['var ', 'let ', 'const ', 'return ', 'int ', 'float ', 'string ', 'printf', 'println', 'Console.WriteLine', 'System.out.println']):
                                errors.append({
                                    "line": idx + 1,
                                    "title": "Missing Semicolon",
                                    "what_happened": "The statement does not end with a semicolon, which is required in C-style languages.",
                                    "mental_model": "Semicolons in C-style languages are like periods in sentences - they tell the computer the statement is complete. Without them, the computer doesn't know where one statement ends.",
                                    "rule_of_thumb": "Always end your statements with a semicolon (;) in C-style languages."
                                })
                                fixed_lines[idx] = line + ';'
        
        elif lang in ["html", "xml"]:
            # Check for unclosed tags
            for idx, line in enumerate(lines):
                open_tags = line.count('<') - line.count('</') - line.count('/>')
                if open_tags > 0:
                    errors.append({
                        "line": idx + 1,
                        "title": "Unclosed Tag",
                        "what_happened": f"The line has more opening tags than closing tags, suggesting an unclosed HTML/XML element.",
                        "mental_model": "HTML tags work like bookends - every opening tag like <div> needs a matching closing tag like </div>. Without the closing tag, the element remains open.",
                        "rule_of_thumb": "For every opening tag, ensure you have a corresponding closing tag with the same name."
                    })
        
        elif lang == "css":
            # Check for missing semicolons in CSS rules
            for idx, line in enumerate(lines):
                if ':' in line and not line.endswith(';') and not line.endswith('{') and not line.endswith('}'):
                    if not line.strip().startswith('/*'):
                        errors.append({
                            "line": idx + 1,
                            "title": "Missing Semicolon",
                            "what_happened": "The CSS property value is not terminated with a semicolon.",
                            "mental_model": "CSS properties are like settings - each one needs a semicolon to tell the browser the setting is complete.",
                            "rule_of_thumb": "Always end CSS property declarations with a semicolon (;)."
                        })
                        fixed_lines[idx] = line + ';'
        
        elif lang == "sql":
            # SQL-specific syntax fixes
            # Balance single quotes
            single_quote_count = code_text.count("'")
            if single_quote_count % 2 != 0:
                errors.append({
                    "line": 1,
                    "title": "Unclosed Quote",
                    "what_happened": "The parser found an odd number of single quotes, meaning one quote is not properly closed.",
                    "mental_model": "Quotes in SQL work like opening and closing quotation marks - every opening ' needs a matching closing ' to wrap the text. Like opening a book without closing it.",
                    "rule_of_thumb": "Always match your quotes: for every single quote you open, ensure you close it."
                })
                # Add closing quote at the end
                if fixed_lines:
                    fixed_lines[-1] = fixed_lines[-1] + "'"
            
            # Balance double quotes
            double_quote_count = code_text.count('"')
            if double_quote_count % 2 != 0:
                errors.append({
                    "line": 1,
                    "title": "Unclosed Quote",
                    "what_happened": "The parser found an odd number of double quotes, meaning one quote is not properly closed.",
                    "mental_model": "Double quotes work like single quotes - every opening \" needs a matching closing \" to wrap the text.",
                    "rule_of_thumb": "Always match your double quotes: for every opening \", ensure you close it."
                })
                if fixed_lines:
                    fixed_lines[-1] = fixed_lines[-1] + '"'
            
            # Ensure statement termination (semicolon) for main statements
            # Skip if already has semicolon
            has_semicolon = any(line.strip().endswith(';') for line in lines)
            if not has_semicolon and code_text.strip():
                # Check if it's a SQL statement (not a comment or block)
                sql_keywords = ['select', 'insert', 'update', 'delete', 'create', 'alter', 'drop', 'grant', 'revoke']
                has_sql_statement = any(kw in code_text.lower() for kw in sql_keywords)
                if has_sql_statement:
                    errors.append({
                        "line": len(lines),
                        "title": "Missing Semicolon",
                        "what_happened": "The SQL statement is not terminated with a semicolon, which most SQL dialects require.",
                        "mental_model": "SQL statements are like sentences - they need a period (semicolon) to tell the database the statement is complete. Without it, the database waits for more.",
                        "rule_of_thumb": "Always end your SQL statements with a semicolon (;) to properly terminate them."
                    })
                    # Add semicolon to the last non-empty line
                    for idx in range(len(fixed_lines) - 1, -1, -1):
                        if fixed_lines[idx].strip():
                            fixed_lines[idx] = fixed_lines[idx] + ';'
                            break
        
        return '\n'.join(fixed_lines)

    def _parse_json(self, raw: str, filename: str) -> dict:
        clean = raw.strip()
        if clean.startswith("```json"): clean = clean[7:]
        if clean.startswith("```"): clean = clean[3:]
        if clean.endswith("```"): clean = clean[:-3]
        try:
            parsed = json.loads(clean.strip())
            if "errors" not in parsed or not isinstance(parsed["errors"], list):
                parsed["errors"] = []
            
            # Ensure backward compatibility: if errors only have 'issue' field, add default values for new fields
            for err in parsed["errors"]:
                if "title" not in err:
                    err["title"] = err.get("issue", "Error")[:50]  # Use first 50 chars of issue as title
                if "what_happened" not in err:
                    err["what_happened"] = err.get("issue", "An error occurred.")
                if "mental_model" not in err:
                    err["mental_model"] = "Review the syntax rules for this language."
                if "rule_of_thumb" not in err:
                    err["rule_of_thumb"] = "Follow best practices and check your syntax."
            
            return parsed
        except Exception:
            ext = filename.split(".")[-1].lower() if "." in filename else "plaintext"
            return {
                "language": ext,
                "errors": [{"line": 1, "title": "Parse Error", "what_happened": "Could not parse the AI response.", "mental_model": "The response format was invalid.", "rule_of_thumb": "Check the API response format."}],
                "review": clean[:400],
                "fixed_code": clean
            }

brain = DebuggerBrain()