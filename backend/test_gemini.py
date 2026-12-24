from app.gemini_client import generate_response

prompt = "Introduce yourself as the AI assistant of Twiggy Genie in two simple sentences."

response = generate_response(prompt)

print("\n========== GEMINI RESPONSE ==========")
print(response)
print("=====================================")
