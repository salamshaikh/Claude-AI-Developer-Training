"""Demo 6.8 - Integrate Claude with an external REST API.

Run:  python -m demos.lesson6.d18_rest_api_tool
Offline classroom?  set OFFLINE_MODE=1 (uses data/weather_sample.json)

Claude decides it needs live data and asks for get_weather(city). OUR code
calls the Open-Meteo REST API (with an allow-list, timeout and validation)
and hands the JSON back. Claude never sees your network, keys or URLs.
The third question asks for an unsupported city to show error handling.
"""
from common.claude import banner
from common.tool_loop import run_tool_loop
from tools.registry import CALCULATOR_TOOL, WEATHER_TOOL, run_tool

SYSTEM = ("You help Aster Freight dispatchers plan deliveries. Use get_weather for current "
          "conditions. If the tool result says 'offline sample', tell the user it is not live data.")

for q in ["Is the weather in Manchester OK for deliveries right now?",
          "Compare current temperatures in Mumbai and Dubai.",
          "What's the weather in Atlantis?"]:
    banner(f"USER: {q}")
    answer, _ = run_tool_loop([{"role": "user", "content": q}], [WEATHER_TOOL, CALCULATOR_TOOL],
                              run_tool, system=SYSTEM)
    print("\nFINAL:", answer)
