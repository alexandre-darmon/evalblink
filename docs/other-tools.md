# evalblink and other tools

evalblink compares prompts and models on your own data, and says whether the difference is real: see [why evalblink](https://github.com/alexandre-darmon/evalblink#why-evalblink). Other tools do other jobs better. Use:

- **[promptfoo](https://github.com/promptfoo/promptfoo)** if you work in JavaScript, or want red-teaming and security scans, or a web viewer to compare outputs side by side.
- **[DeepEval](https://github.com/confident-ai/deepeval)** if you want LLM tests written like pytest unit tests, with many ready-made metrics for RAG and agents.
- **[Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai)** if you evaluate agents that use tools in sandboxes, or run published research benchmarks.
- **[openbench](https://github.com/groq/openbench)** if you want standard public benchmarks (knowledge, maths, coding) across many providers.
- **Tracing platforms such as [Langfuse](https://github.com/langfuse/langfuse)** if you need to watch production traffic, trace multi-step calls and collect user feedback. evalblink tests before you ship; they watch after.
