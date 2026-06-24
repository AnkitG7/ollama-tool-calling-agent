import os
import requests
from typing import Any

TOOL_NAME: str = "get_current_weather"

TOOL_DEFINITION: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": TOOL_NAME,
        "description": "Get the current weather for a specific city/location.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "The city and state/country, e.g. San Francisco, CA or Tokyo, Japan",
                },
            },
            "required": ["location"],
        },
    },
}


def execute(**kwargs: Any) -> str:
    """
    Executes the weather tool to retrieve current weather from OpenWeatherMap.

    Args:
        location (str): The location name.

    Returns:
        str: Weather description or error message.
    """
    location = kwargs.get("location")
    if not location:
        return "Error: Missing required argument 'location'."

    api_key = os.getenv("WEATHER_API_KEY")
    if not api_key or api_key == "your_openweathermap_api_key" or not api_key.strip():
        return "Error: WEATHER_API_KEY is not configured or is missing from the environment."

    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"q": location, "appid": api_key, "units": "metric"}

    try:
        response = requests.get(url, params=params, timeout=10)

        if response.status_code == 401:
            return "Error: Invalid OpenWeatherMap API key. Please check your WEATHER_API_KEY in the .env file."
        elif response.status_code == 404:
            return f"Error: Location '{location}' not found. Please provide a valid city name."
        elif response.status_code != 200:
            return f"Error: OpenWeatherMap API returned status code {response.status_code}."

        data = response.json()

        weather_desc = data["weather"][0]["description"]
        temp = data["main"]["temp"]
        feels_like = data["main"]["feels_like"]
        humidity = data["main"]["humidity"]
        wind_speed = data["wind"]["speed"]
        city_name = data["name"]
        country = data["sys"]["country"]

        return (
            f"Current weather in {city_name}, {country}:\n"
            f"- Temperature: {temp}°C (feels like {feels_like}°C)\n"
            f"- Conditions: {weather_desc.capitalize()}\n"
            f"- Humidity: {humidity}%\n"
            f"- Wind Speed: {wind_speed} m/s"
        )
    except requests.exceptions.Timeout:
        return "Error: The request to OpenWeatherMap timed out. Please try again later."
    except requests.exceptions.RequestException as e:
        return f"Error: Network issue connecting to OpenWeatherMap API. Details: {e}"
    except (KeyError, IndexError):
        return "Error: Failed to parse weather data from the API response."
