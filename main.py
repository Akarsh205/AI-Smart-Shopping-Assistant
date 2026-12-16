import os
from dotenv import load_dotenv
from crewai import Agent, Task, Crew, LLM

from search_products import search_products

# Load API key from .env
from pathlib import Path
load_dotenv(Path(__file__).resolve().parent / ".env")

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError(
        "GEMINI_API_KEY not found. Please add it to your .env file."
    )

# Configure Gemini
llm = LLM(
    model="gemini/gemini-3.5-flash",
    api_key=api_key
)

# Create shopping agent
shopping_agent = Agent(
    role="Smart Shopping Assistant",
    goal=(
        "Understand shopping requests and recommend suitable "
        "products within the user's budget."
    ),
    backstory=(
        "You are a helpful shopping expert who gives practical, "
        "budget-friendly recommendations based on product search results."
    ),
    llm=llm,
    verbose=True
)

# Create shopping task
shopping_task = Task(
    description=(
        "The user wants: {shopping_request}. "
        "Their budget is Rs. {budget}. "
        "Their preferred style is {style}. "
        "Here are the product search results: {search_results}. "

        "Recommend exactly three suitable options if enough relevant "
        "results are available. If there are fewer than three, explain "
        "that clearly instead of inventing products. "

        "For each option, explain its features, estimated price if "
        "available, and suitability. Do not invent prices, product "
        "details, or availability. Do not claim that prices are live "
        "or verified."
    ),
    expected_output=(
        "Provide product recommendations in a clear format. "
        "Include a comparison table with Product Option, Estimated Price, "
        "Features, and Value for Money. "
        "Identify the best value-for-money option and explain why. "
        "Finish with a final recommendation based on the user's budget "
        "and preferences. Include product links when available."
    ),
    agent=shopping_agent
)

# Create shopping crew
shopping_crew = Crew(
    agents=[shopping_agent],
    tasks=[shopping_task],
    verbose=True
)



def run_shopping_assistant(
    shopping_request,
    budget,
    style,
    search_results=None
):
    """
    Run the CrewAI shopping assistant using
    product results supplied by the Streamlit frontend.
    """

    if search_results is None:
        search_results = search_products(shopping_request)

    result = shopping_crew.kickoff(
        inputs={
            "shopping_request": shopping_request,
            "budget": budget,
            "style": style,
            "search_results": search_results
        }
    )

    return result



# Run from the terminal
if __name__ == "__main__":

    request = input("What would you like to shop for? ")
    budget = input("What is your budget in rupees? ")
    style = input("What style do you prefer? ")

    print("\nSearching for products...\n")

    result = run_shopping_assistant(
        shopping_request=request,
        budget=budget,
        style=style
    )

    print("\n===== SHOPPING RECOMMENDATIONS =====\n")
    print(result)
