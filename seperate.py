from google import genai
client = genai.Client(api_key="AIzaSyCOXQylI3eO0Op4VJaFKM78frClgo75bIM")

print("Available models:")
for m in client.models.list():
    print(m.name)