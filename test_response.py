
from response_engine import generate_response

# Test customer intent
customer_intent = "general_query"

# Generate Tamil customer support reply
result = generate_response(customer_intent)

print("\n--- KURAL AI CUSTOMER RESPONSE ---")
print("Customer Intent:", result["intent"])
print("Kural AI Reply:", result["reply"])
