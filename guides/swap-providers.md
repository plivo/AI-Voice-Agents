# Swap a provider

Every agent names its three models in `agent.py`: `stt` turns speech into text, `llm` decides what to say and `tts` speaks. To use another provider for one of them, change that entry and its import. The prompt and the tools stay as they are.

This agent uses ElevenLabs for both speech models and Anthropic for the language model. Take only the lines you want:

```python
from pipecat.services.anthropic.llm import AnthropicLLMService
from pipecat.services.elevenlabs.stt import ElevenLabsRealtimeSTTService
from pipecat.services.elevenlabs.tts import ElevenLabsTTSService

agent = Agent(
    ...,
    stt=lambda: ElevenLabsRealtimeSTTService(
        api_key=os.environ["ELEVENLABS_API_KEY"],
        settings=ElevenLabsRealtimeSTTService.Settings(language="en"),
    ),
    llm=lambda: AnthropicLLMService(
        api_key=os.environ["ANTHROPIC_API_KEY"],
        settings=AnthropicLLMService.Settings(model="claude-sonnet-5-5"),
    ),
    tts=lambda: ElevenLabsTTSService(
        api_key=os.environ["ELEVENLABS_API_KEY"],
        settings=ElevenLabsTTSService.Settings(voice="SAz9YHcvj6GT2YYXdXww"),
    ),
)
```

Then:

1. In `requirements.txt`, name the providers you use between the brackets, such as `pipecat-ai[anthropic,elevenlabs]`. Run `uv pip install -r requirements.txt` again.
2. Add the new keys to `.env`.
3. Make a test call and listen to the end. Language models differ in how well they follow a prompt. Some say goodbye twice, or stay on the line after it.

On Pipecat Cloud, also set the secret again and run `pipecat cloud deploy --force`, as the folder's README shows.

[Pipecat's list](https://docs.pipecat.ai/api-reference/server/services/supported-services) has every service. Each service's page gives its import and settings.
