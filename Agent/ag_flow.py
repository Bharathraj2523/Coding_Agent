from dotenv import load_dotenv
import os
from langchain_google_genai import ChatGoogleGenerativeAI
from states import *
from prompts import *
from langgraph.graph import StateGraph
from langgraph.prebuilt import create_react_agent
from tools import *
from langgraph.constants import END
import json

load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
llm = ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=api_key)

def planner_agent(state : dict) -> dict:
    prompt = planner_prompt(state["user_prompt"])
    response = llm.with_structured_output(Plan).invoke(prompt)
    
    return {"plan" : response}

def architect_agent(state : dict) -> dict:
    prompt = architect_prompt(state["plan"])
    response = llm.with_structured_output(TaskPlan).invoke(prompt)

    response.plan = state["plan"]

    return {"task_plan" : response}

def developer_agent(state : dict) -> dict:
    
    coder_state = state.get("coder_state")
    if coder_state is None:
        coder_state = CoderState(task_plan=state["task_plan"], current_step_idx=0)

    steps = coder_state.task_plan.implementation_steps

    if coder_state.current_step_idx >= len(steps):
        return { "coder_state" : coder_state,
                 "status" : "Done"}

    current_task = steps[coder_state.current_step_idx]
    
    # Get existing content and minimal context
    existing_content = read_file.invoke({"path": current_task.filepath})
    
    # Only load context for files that might be related
    context_info = ""
    if current_task.filepath.endswith('.html'):
        # For HTML, check if CSS and JS exist
        try:
            css_content = read_file.invoke({"path": 'style.css'})
            if css_content.strip():
                context_info += f"\n--- style.css ---\n{css_content[:500]}...\n"
        except:
            pass
        try:
            js_content = read_file.invoke({"path": 'script.js'})
            if js_content.strip():
                context_info += f"\n--- script.js ---\n{js_content[:500]}...\n"
        except:
            pass
    elif current_task.filepath.endswith('.js'):
        # For JS, check HTML for elements
        try:
            html_content = read_file.invoke({"path": 'index.html'})
            if html_content.strip():
                context_info += f"\n--- index.html ---\n{html_content[:300]}...\n"
        except:
            pass

    system_prompt = coder_system_prompt()
    user_prompt = (
        f"IMPLEMENTATION TASK: {current_task.task_description}\n"
        f"TARGET FILE: {current_task.filepath}\n"
        f"CURRENT FILE CONTENT:\n{existing_content}\n"
        f"PROJECT CONTEXT (other files):\n{context_info}\n"
        f"STEP {coder_state.current_step_idx + 1} of {len(steps)}\n\n"
        "CRITICAL INSTRUCTIONS:\n"
        "1. Review ALL project files to ensure integration\n"
        "2. Implement COMPLETE, FUNCTIONAL code\n"
        "3. Ensure all referenced elements exist in other files\n"
        "4. Use write_file(path, content) to save your changes\n"
        "5. After writing, use validation tools to check your work"
    )

    # Simplified tools - no validation during development to improve speed
    coder_tools = [read_file, write_file, list_files, get_current_directory]
    
    react_agent = create_react_agent(llm, coder_tools)

    try:
        # Execute the task once without retries
        result = react_agent.invoke({"messages": [{"role": "system", "content": system_prompt},
                                                 {"role": "user", "content": user_prompt}]})
        print(f"Completed task {coder_state.current_step_idx + 1}: {current_task.filepath}")
                
    except Exception as e:
        print(f"Error in developer agent: {str(e)}")

    coder_state.current_step_idx += 1
    return {"coder_state": coder_state}



def final_validator_agent(state : dict) -> dict:
    """Final validation agent that ensures the complete application works."""
    print("Running final validation...")
    
    # Validate all files
    validation_results = []
    
    # Check if all required files exist
    required_files = ['index.html', 'style.css', 'script.js']
    for file in required_files:
        try:
            content = read_file.invoke({"path": file})
            if not content.strip():
                validation_results.append(f"ERROR: {file} is empty")
                continue
                
            # File-specific validation
            if file.endswith('.html'):
                result = validate_html.invoke({"file_path": file})
            elif file.endswith('.js'):
                result = validate_js_syntax.invoke({"file_path": file})
            elif file.endswith('.css'):
                result = validate_css_syntax.invoke({"file_path": file})
            
            validation_results.append(f"{file}: {result}")
            
        except Exception as e:
            validation_results.append(f"ERROR: Could not validate {file}: {str(e)}")
    
    # Check integration
    try:
        html_content = read_file.invoke({"path": 'index.html'})
        js_content = read_file.invoke({"path": 'script.js'})
        css_content = read_file.invoke({"path": 'style.css'})
        
        # Check if HTML references the right files
        if 'script.js' not in html_content:
            validation_results.append("ERROR: HTML does not link to script.js")
        if 'style.css' not in html_content:
            validation_results.append("ERROR: HTML does not link to style.css")
        
        # Check if JS references HTML elements
        if 'getElementById' in js_content or 'querySelector' in js_content:
            # Basic check - in production, would parse more thoroughly
            validation_results.append("JS: Contains DOM manipulation (good)")
        
    except Exception as e:
        validation_results.append(f"ERROR: Integration check failed: {str(e)}")
    
    print("Final Validation Results:")
    for result in validation_results:
        print(f"  {result}")
    
    # Determine if validation passed
    has_errors = any("ERROR" in result for result in validation_results)
    
    return {
        "validation_results": validation_results,
        "validation_passed": not has_errors,
        "status": "Validation Complete"
    }
    
graph = StateGraph(dict)

graph.add_node("planner", planner_agent)
graph.add_node("architect", architect_agent)
graph.add_node("developer", developer_agent)
graph.add_node("final_validator", final_validator_agent)

graph.add_edge("planner", "architect")
graph.add_edge("architect", "developer")
graph.add_conditional_edges(
    "developer",
    lambda s: "final_validator" if s.get("status") == "Done" else "developer",
    {"final_validator": "final_validator", "developer": "developer"}
)
graph.add_edge("final_validator", END)
graph.set_entry_point("planner")

agent = graph.compile()

if __name__ == "__main__":
    #prompt = input("Write The Querry :) \n")
    result = agent.invoke({"user_prompt": ''' 
    Build a Real-Time Weather Prediction Web Application for India

Core Requirements
Weather Data & API Integration:

Fetch real-time weather using OpenWeatherMap API with dynamic API key input

API Key Management: On page load, check if API key exists in localStorage. If not, display a modal/input field prompting user to enter their API key

If no API key is provided, display full UI with placeholder data and a prominent message: "Enter API key to fetch live weather data"

Support JSON data parsing to display: Temperature (°C), Humidity (%), Wind Speed (km/h), Weather Condition, Feels Like/Min/Max Temperature

Location Features:

Dropdown for 28 Indian States + 8 Union Territories

Auto-display major city weather per state or allow manual city entry

"Detect My Location" button using browser geolocation API

Display current date, time, and city name dynamically

UI/UX Design:

Cloudy-blue gradient background: linear-gradient(to top, #a1c4fd, #c2e9fb)

Moving cloud animations using CSS @keyframes

Dynamic weather icons that change based on conditions (sun, rain, clouds, storm)

Animated transitions when data updates

Responsive design (mobile + desktop)

Fonts: "Poppins" or "Nunito"

Interactivity:

API key input modal/field with "Save" button (stores in localStorage)

"Edit API Key" option in settings/corner icon

Refresh button to update weather data

Smooth hover effects on all buttons

UI Sections:

Header: "India Weather Live 🌤️" + API key status indicator

Main Panel: Cloud animation background, weather icon, temperature display

State Selector: Dropdown with all states

Info Cards: Humidity, wind speed, pressure displayed as cards

Footer: "Powered by OpenWeatherMap API"

Bonus Features:

Subtle background sound effects (rain/wind) based on weather

Sunrise/sunset animations using API data

Temperature variation chart for next 24 hours (optional)

Tech Stack: HTML5, CSS3, Vanilla JavaScript (ES6+), JSON API handling
     '''},
                          {"recursion_limit": 500})
    print("Final State:", result)