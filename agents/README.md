# The team behind a video

Seven roles, each one bounded call to a model. The app reads this folder on every call, so a change here works at once, without a rebuild.

- `agents.json`: the provider, model and token ceiling per role. `"owner"` means the model chosen on the Settings page. `max_tokens` limits what one answer may write, thinking included.
- `prompts/<role>/<version>.md`: what the role is told. To change a prompt, copy it to a new version and point `prompt` at it. The old one stays, so you can go back.
