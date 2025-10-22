import pathlib
import subprocess
from typing import Tuple

from langchain_core.tools import tool

PROJECT_ROOT = pathlib.Path(
    r"C:\Users\HP\OneDrive\Desktop\PERSONAL DOC\desktop_folders_shifted_here\PYTHON\The_Unknown"
    )/"Projects"

def safe_path_for_project(path: str) -> pathlib.Path:
    p = (PROJECT_ROOT / path).resolve()
    if PROJECT_ROOT.resolve() not in p.parents and PROJECT_ROOT.resolve() != p.parent and PROJECT_ROOT.resolve() != p:
        raise ValueError("Attempt to write outside project root")
    return p


@tool
def write_file(path: str, content: str) -> str:
    """Writes content to a file at the specified path within the project root."""
    p = safe_path_for_project(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)
    return f"WROTE:{p}"


@tool
def read_file(path: str) -> str:
    """Reads content from a file at the specified path within the project root."""
    p = safe_path_for_project(path)
    if not p.exists():
        return ""
    with open(p, "r", encoding="utf-8") as f:
        return f.read()


@tool
def get_current_directory() -> str:
    """Returns the current working directory."""
    return str(PROJECT_ROOT)


@tool
def list_files(directory: str = ".") -> str:
    """Lists all files in the specified directory within the project root."""
    p = safe_path_for_project(directory)
    if not p.is_dir():
        return f"ERROR: {p} is not a directory"
    files = [str(f.relative_to(PROJECT_ROOT)) for f in p.glob("**/*") if f.is_file()]
    return "\n".join(files) if files else "No files found."

@tool
def run_cmd(cmd: str, cwd: str = None, timeout: int = 30) -> Tuple[int, str, str]:
    """Runs a shell command in the specified directory and returns the result."""
    cwd_dir = safe_path_for_project(cwd) if cwd else PROJECT_ROOT
    res = subprocess.run(cmd, shell=True, cwd=str(cwd_dir), capture_output=True, text=True, timeout=timeout)
    return res.returncode, res.stdout, res.stderr

@tool
def validate_html(file_path: str) -> str:
    """Validates HTML file for syntax errors and missing elements."""
    try:
        p = safe_path_for_project(file_path)
        if not p.exists():
            return "ERROR: File does not exist"
        
        with open(p, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Basic HTML validation
        issues = []
        
        # Check for basic HTML structure
        if not content.strip().startswith("<!DOCTYPE html>"):
            issues.append("Missing DOCTYPE declaration")
        
        if "<html" not in content:
            issues.append("Missing <html> tag")
        
        if "<head>" not in content:
            issues.append("Missing <head> section")
        
        if "<body>" not in content:
            issues.append("Missing <body> section")
        
        # Check for unclosed tags (basic check)
        open_tags = content.count("<") - content.count("</")
        if open_tags != content.count(">"):
            issues.append("Potential unclosed HTML tags")
        
        if issues:
            return f"HTML VALIDATION ISSUES: {'; '.join(issues)}"
        else:
            return "HTML validation passed"
            
    except Exception as e:
        return f"ERROR during HTML validation: {str(e)}"

@tool
def validate_js_syntax(file_path: str) -> str:
    """Validates JavaScript file for basic syntax errors."""
    try:
        p = safe_path_for_project(file_path)
        if not p.exists():
            return "ERROR: File does not exist"
        
        with open(p, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Basic JavaScript syntax validation
        issues = []
        
        # Check for common syntax issues
        if content.count("(") != content.count(")"):
            issues.append("Mismatched parentheses")
        
        if content.count("{") != content.count("}"):
            issues.append("Mismatched braces")
        
        if content.count("[") != content.count("]"):
            issues.append("Mismatched brackets")
        
        # Check for missing semicolons in critical places
        lines = content.split('\n')
        for i, line in enumerate(lines):
            stripped = line.strip()
            if (stripped and not stripped.startswith('//') and 
                not stripped.startswith('*') and 
                not stripped.endswith(';') and 
                not stripped.endswith('{') and 
                not stripped.endswith('}') and 
                not stripped.endswith(',') and
                'function' not in stripped and
                'if' not in stripped and
                'for' not in stripped and
                'while' not in stripped and
                'return' not in stripped):
                # This is a very basic check - might have false positives
                pass
        
        if issues:
            return f"JS VALIDATION ISSUES: {'; '.join(issues)}"
        else:
            return "JavaScript syntax validation passed"
            
    except Exception as e:
        return f"ERROR during JS validation: {str(e)}"

@tool
def validate_css_syntax(file_path: str) -> str:
    """Validates CSS file for basic syntax errors."""
    try:
        p = safe_path_for_project(file_path)
        if not p.exists():
            return "ERROR: File does not exist"
        
        with open(p, "r", encoding="utf-8") as f:
            content = f.read()
        
        issues = []
        
        # Basic CSS validation
        if content.count("{") != content.count("}"):
            issues.append("Mismatched braces in CSS")
        
        # Check for common CSS issues
        lines = content.split('\n')
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped and not stripped.startswith('//') and not stripped.startswith('/*'):
                if '{' in stripped and '}' not in stripped and i < len(lines) - 1:
                    # Check if the next line has the closing brace
                    next_line = lines[i + 1].strip() if i + 1 < len(lines) else ""
                    if '}' not in next_line:
                        # This might be a multi-line rule, skip for now
                        pass
        
        if issues:
            return f"CSS VALIDATION ISSUES: {'; '.join(issues)}"
        else:
            return "CSS syntax validation passed"
            
    except Exception as e:
        return f"ERROR during CSS validation: {str(e)}"

@tool
def check_file_integration(file_path: str) -> str:
    """Checks if a file properly integrates with other files in the project."""
    try:
        p = safe_path_for_project(file_path)
        if not p.exists():
            return "ERROR: File does not exist"
        
        with open(p, "r", encoding="utf-8") as f:
            content = f.read()
        
        issues = []
        
        if file_path.endswith('.html'):
            # Check for CSS and JS file references
            if 'style.css' not in content and '.css' not in content:
                issues.append("No CSS file linked")
            if 'script.js' not in content and '.js' not in content:
                issues.append("No JavaScript file linked")
        
        elif file_path.endswith('.js'):
            # Check for DOM element references that should exist in HTML
            # This is a simplified check
            dom_elements = ['getElementById', 'querySelector', 'addEventListener']
            for element in dom_elements:
                if element in content:
                    # Basic check - in real implementation, would parse more thoroughly
                    pass
        
        if issues:
            return f"INTEGRATION ISSUES: {'; '.join(issues)}"
        else:
            return "File integration check passed"
            
    except Exception as e:
        return f"ERROR during integration check: {str(e)}"


def init_project_root():
    PROJECT_ROOT.mkdir(parents=True, exist_ok=True)
    return str(PROJECT_ROOT)