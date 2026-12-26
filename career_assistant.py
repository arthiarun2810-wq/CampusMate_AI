from google import genai
from dotenv import load_dotenv
import os

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

def career_assistant():

    print("\n===== CAREER ASSISTANT =====")
    print("Ask about:")
    print("1. Programming Skills")
    print("2. Project Ideas")
    print("3. Internship Preparation")
    print("4. Placement Guidance")
    print("5. Back")

    while True:
        choice = input("\nEnter choice: ")

        if choice == "5":
            break

        topics = {
            "1": "Suggest programming skills for a college student.",
            "2": "Suggest unique beginner-friendly project ideas.",
            "3": "Explain how to prepare for internships.",
            "4": "Give a beginner-friendly placement preparation plan."
        }

        if choice not in topics:
            print("Invalid choice.")
            continue

        language = input("Language (Tamil/English/Tanglish): ")

        prompt = f"""
        You are CampusMate AI Career Assistant.
        Help a college student with career guidance.
        Explain in {language}.
        Use simple beginner-friendly language.
        {topics[choice]}
        """

        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt
            )

            print("\nCampusMate AI:")
            print(response.text)

        except Exception as error:
            print("Error:", error)


if __name__ == "__main__":
    career_assistant()