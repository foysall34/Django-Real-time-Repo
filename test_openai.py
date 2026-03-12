from openai import OpenAI

client = OpenAI()

response = client.responses.create(
    model="gpt-5",
    input=" OpenAI API connect "
)

print(response.output_text)