# Agent design: sources

> Background research, not binding. Binding rules: [engineering.md](../engineering.md).

Evidence behind [agent-design.md](agent-design.md). Keys match the `[KEY]` references there. Dates are publication dates where known. "Live" means a current docs page, read on 2026-11-26/27.

| Key | Source |
|---|---|
| BEA | Anthropic, "Building effective agents", 2024-12-19. https://www.anthropic.com/engineering/building-effective-agents |
| MARS | Anthropic, "How we built our multi-agent research system", 2025-06-13. https://www.anthropic.com/engineering/multi-agent-research-system |
| MAWHEN | Anthropic, "Building multi-agent systems: when and how to use them", 2026-01-23. https://claude.com/blog/building-multi-agent-systems-when-and-how-to-use-them |
| CTX | Anthropic, "Effective context engineering for AI agents", 2025-09-29. https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents |
| CR | Anthropic, "Introducing Contextual Retrieval", 2024-09-19 (the "under 200k tokens, include it all" guidance). https://www.anthropic.com/news/contextual-retrieval |
| TOOLS | Anthropic, "Writing effective tools for agents — with agents", 2025-09-11. https://www.anthropic.com/engineering/writing-tools-for-agents |
| EVALS | Anthropic, "Demystifying evals for AI agents", 2026-01-09. https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents · "Develop tests" (live). https://platform.claude.com/docs/en/test-and-evaluate/develop-tests |
| CLAUDE-PROMPT | Anthropic docs (live): Prompting best practices; Prompting Claude Sonnet 5; Prompting Claude Sonnet 5.5. https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices |
| CLAUDE-HALL | Anthropic docs (live), "Reduce hallucinations". https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-hallucinations |
| CLAUDE-API | Anthropic docs (live): API errors; Refusals and fallback; Structured outputs; Prompt caching; Thinking; Effort; API versioning; Rate limits. https://platform.claude.com/docs/en/api/errors · https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback · https://platform.claude.com/docs/en/build-with-claude/thinking · https://platform.claude.com/docs/en/build-with-claude/effort · https://platform.claude.com/docs/en/api/versioning · https://platform.claude.com/docs/en/build-with-claude/prompt-caching |
| COG | Cognition, "Don't build multi-agents", 2025-06-12, and "Multi-agents: what's actually working", 2026-04-22. https://cognition.com/blog/multi-agents-working |
| LC-MA | LangChain, "How and when to build multi-agent systems", 2025-06-16. https://www.langchain.com/blog/how-and-when-to-build-multi-agent-systems |
| LC-BENCH | LangChain, "Benchmarking multi-agent architectures", 2025-06-10. https://www.langchain.com/blog/benchmarking-multi-agent-architectures |
| MANUS | Manus, "Context engineering for AI agents: lessons from building Manus", 2025-07-18. https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus |
| ROT | Chroma, "Context rot", 2025-07-14. https://www.trychroma.com/research/context-rot |
| LOST | Liu et al., "Lost in the middle", TACL 2023. https://arxiv.org/abs/2307.03172 |
| MULTITURN | Laban et al., "LLMs get lost in multi-turn conversation", 2025. https://arxiv.org/abs/2505.06120 |
| IFSCALE | Jaroslawicz et al., "How many instructions can LLMs follow at once?", 2025. https://arxiv.org/abs/2507.11538 · Harada et al., ManyIFEval, EMNLP 2025. https://arxiv.org/abs/2509.21051 |
| PERSONA | Zheng et al., EMNLP Findings 2024. https://arxiv.org/abs/2311.10054 · Wharton GAIL, "Playing pretend", 2025-12. https://gail.wharton.upenn.edu/research-and-insights/playing-pretend-expert-personas/ · Hu et al., PRISM, 2026. https://arxiv.org/abs/2603.18507 |
| OAI-PG | OpenAI, GPT-4.1 prompting guide (2025). https://developers.openai.com/cookbook/examples/gpt4-1_prompting_guide · GPT-5 prompting guide. https://developers.openai.com/cookbook/examples/gpt-5/gpt-5_prompting_guide |
| OAI-FC | OpenAI docs (live): Function calling; Structured outputs; Prompt engineering. https://developers.openai.com/api/docs/guides/function-calling |
| OAI-AGENTS | OpenAI Agents SDK docs (live): multi-agent, handoffs, guardrails, human-in-the-loop. https://openai.github.io/openai-agents-python/multi_agent/ |
| 12F | HumanLayer, "12-Factor Agents", 2025. https://github.com/humanlayer/12-factor-agents |
| MAST | Cemri et al., "Why do multi-agent LLM systems fail?", NeurIPS 2025. https://arxiv.org/abs/2503.13657 |
| SCALE | Kim et al. (Google Research/MIT), "Towards a science of scaling agent systems", 2025-12. https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work/ |
| WHOWHEN | Zhang et al., "Which agent causes task failures and when?", ICML 2025 (best method: 53.5% agent-level, 14.2% step-level accuracy). https://arxiv.org/abs/2505.00212 |
| SWEAGENT | Yang et al., "SWE-agent: agent-computer interfaces", NeurIPS 2024. https://arxiv.org/abs/2405.15793 |
| LONGFUNC | Kate et al., "LongFuncEval", 2025. https://arxiv.org/abs/2505.10570 |
| SPEAK | Tam et al., "Let me speak freely?", EMNLP 2024. https://arxiv.org/abs/2408.02442 · .txt, "Say what you mean" (rebuttal). https://blog.dottxt.ai/say-what-you-mean.html · JSONSchemaBench, 2025. https://arxiv.org/abs/2501.10868 |
| LITELLM | LiteLLM docs (live): Anthropic provider, JSON mode, drop_params, prompt caching, budgets. https://docs.litellm.ai/docs/providers/anthropic · GitHub issues #51230, #42717, #53478, #53521. https://github.com/BerriAI/litellm/issues |
| SELFCORR | Huang et al., "LLMs cannot self-correct reasoning yet", ICLR 2024. https://arxiv.org/abs/2310.01798 · Kamoi et al., TACL 2024. https://arxiv.org/abs/2406.01297 · Stechly et al., ICLR 2025. https://arxiv.org/abs/2402.08115 · Tyen et al., ACL Findings 2024. https://arxiv.org/abs/2311.08516 |
| CRITIC | Gou et al., "CRITIC", ICLR 2024. https://arxiv.org/abs/2305.11738 |
| SELFREF | Madaan et al., "Self-Refine", NeurIPS 2023. https://arxiv.org/abs/2303.17651 |
| REWARDHACK | Pan et al., "Spontaneous reward hacking in iterative self-refinement", 2024. https://arxiv.org/abs/2407.04549 |
| SELFPREF | Panickssery et al., NeurIPS 2024. https://arxiv.org/abs/2404.13076 · Pombal et al., 2026. https://arxiv.org/abs/2604.06996 |
| JUDGE | Zheng et al., "Judging LLM-as-a-judge", NeurIPS 2023. https://arxiv.org/abs/2306.05685 · Husain, "Using LLM-as-a-judge" and "AI evals FAQ". https://hamel.dev/blog/posts/llm-judge/ · Yan, "Evaluating LLM-evaluators". https://eugeneyan.com/writing/llm-evaluators/ · Choi et al., "Debate or vote", NeurIPS 2025. https://arxiv.org/abs/2508.17536 · OpenAI, "Finding GPT-4's mistakes with GPT-4", 2024. https://openai.com/index/finding-gpt4s-mistakes-with-gpt-4/ |
| COVE | Dhuliawala et al., "Chain-of-verification", 2023. https://arxiv.org/abs/2309.11495 · Min et al., FActScore, EMNLP 2023. https://arxiv.org/abs/2305.14251 · Wei et al., SAFE, NeurIPS 2024. https://arxiv.org/abs/2403.18802 |
| MEM | Sumers et al., CoALA, 2023. https://arxiv.org/abs/2309.02427 · LangChain memory docs and LangMem. https://langchain-ai.github.io/langmem/concepts/conceptual_guide/ · Letta, "Agent memory", 2025. https://www.letta.com/blog/agent-memory · Mem0, 2025. https://arxiv.org/abs/2504.19413 · OpenAI cookbook, context personalization. https://developers.openai.com/cookbook/examples/agents_sdk/context_personalization · Neon, Supabase, Upstash pricing and FAQ pages (live) |
| LCvsRAG | Li et al., "Retrieval augmented generation or long-context LLMs?", EMNLP 2024. https://arxiv.org/abs/2407.16833 |
| MINJA | Dong et al., "MINJA" (memory injection), 2025. https://arxiv.org/abs/2503.03704 |
| VERCEL | Vercel docs (live): function duration, limits, fluid compute, Hobby plan, streaming, Workflows, WAF rate limiting, BotID. https://vercel.com/docs/functions/configuring-functions/duration · https://vercel.com/docs/plans/hobby |
| AISDK | Vercel AI SDK docs (live): loop control, streaming data, tool approvals, resume streams. https://ai-sdk.dev/docs/agents/loop-control |
| OPENAI-NODE | openai-node README: retries and timeouts. https://github.com/openai/openai-node |
| TRIFECTA | Simon Willison, "The lethal trifecta for AI agents", 2025-06-16. https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/ |
| PIPATTERNS | Beurer-Kellner et al., "Design patterns for securing LLM agents against prompt injections", 2025. https://arxiv.org/abs/2506.08837 · Hines et al., "Spotlighting", 2024. https://arxiv.org/abs/2403.14720 |
| CAMEL | Debenedetti et al., "Defeating prompt injections by design" (CaMeL), 2025. https://arxiv.org/abs/2503.18813 |
| OWASP | OWASP Top 10 for LLM Applications 2025 (LLM01, LLM10). https://genai.owasp.org/llmrisk/llm01-prompt-injection/ · OWASP Top 10 for Agentic Applications, 2025-12-09. https://genai.owasp.org/ |
| HAX | Amershi et al., "Guidelines for human-AI interaction", CHI 2019. https://www.microsoft.com/en-us/haxtoolkit/library/ |
| PAIR | Google PAIR, People + AI Guidebook, "Explainability + trust" (live). https://pair.withgoogle.com/chapter/explainability-trust/ |
| NNG | Nielsen Norman Group: "Explainable AI in chat interfaces" (2025-12), "Initial impressions of ChatGPT's agent" (2025-08), "Designing for long waits" (2021), "New users need support with generative-AI tools" (2024). https://www.nngroup.com/articles/explainable-ai/ |
| SMASH | Yocco, Smashing Magazine, "Designing for agentic AI" (2026-02) and "Practical interface patterns for AI transparency" (2026-05). https://www.smashingmagazine.com/2026/02/designing-agentic-ai-practical-ux-patterns/ |
| MAGUI | Microsoft Research, "Magentic-UI", 2025. https://arxiv.org/abs/2507.22358 |
| GONG | Gong, "Does cold email even work any more?", 2025-07-24 (vendor data). https://www.gong.io/blog/does-cold-email-even-work-any-more-heres-what-the-data-says |
| INSTANTLY | Instantly, "Cold email benchmark report 2026" (vendor data). https://instantly.ai/cold-email-benchmark-report-2026 |
| SIGNALFIRE | SignalFire, "We put AI SDR tools to the test", 2025-10-06. https://www.signalfire.com/blog/expert-picks-ai-sdr-tools |
| TC11X | TechCrunch, report on 11x customer claims, 2025-03-24. https://techcrunch.com/2025/03/24/a16z-and-benchmark-backed-11x-has-been-claiming-customers-it-doesnt-have |
| SAASTR | SaaStr, "6 months of AI SDRs". https://www.saastr.com/6-months-of-ai-sdrs-whats-worked-how-they-brought-in-1m/ |
| GMAIL | Google, Email sender guidelines (live). https://support.google.com/a/answer/14229414 |
| CANSPAM | FTC, "CAN-SPAM Act: a compliance guide for business". https://www.ftc.gov/business-guidance/resources/can-spam-act-compliance-guide-business |

**Notes:**
- Cognition's original 2025 post couldn't be fetched directly; it is cited through its 2026 follow-up and LangChain's summary.
- Battlecard and SOSTAC format guidance comes from vendor and practitioner pages (Showpad, Klue, Gong, Crayon; PR Smith's SOSTAC). It isn't separately keyed.
