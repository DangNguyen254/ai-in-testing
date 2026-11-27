# CodeScout: Contextual Problem Statement Enhancement for Software Agents

CodeScout works as a decoupled **pre-execution pipeline** (~9 LLM calls total) that turns a vague issue into a grounded technical spec before your main coding agent takes its first action:

### 1. End-to-End Pipeline Flow

* **Step 0 — AST Repo Graph Construction:** Parse the repository with TreeSitter/AST into a lightweight directed graph $G(\mathcal{R}) = (V, E)$ containing files, classes, functions, imports, and inheritance edges without loading function bodies.
* **Step 1 — High-Level Context Scoping:** Pass the raw issue ($P_0$) and Repo Tree to a scoping LLM equipped only with graph lookup tools (`search_file`, `search_class`, `search_function`) to select a bounded set of $\le 15$ candidate targets (files, classes, or functions).
* **Step 2 — Fine-Grained Context Analysis & Filtering:** Slice the actual code snippet for each target and run parallel LLM calls to score relevance and extract four structured fields: `ROLE_IN_ISSUE`, `FIX_LOCATION_HINTS`, `EXPLORATION_INSIGHTS`, and `ALTERNATIVE_HYPOTHESES`. Drop all snippets below a hard relevance threshold.
* **Step 3 — Problem Synthesis:** Merge $P_0$ with only the surviving analyses into a standardized prompt containing: an enhanced issue description, reproduction steps, expected behavior, targeted exploration hints, fix hints with limitations, and alternate hypotheses.
* **Step 4 — Agent Handoff:** Feed the synthesized spec ($P_{\text{aug}}$) into your unmodified execution agent as its starting prompt.



---

### 2. Key Architectural Rules to Adapt

* **Keep Discovery Isolated from Execution:** Never prompt your runtime agent to pause and self-refine its own spec mid-loop—mixing meta-planning into the execution context degrades performance across models. Run scoping in a separate pre-pass or isolated sub-agent with a clean context window.
* **Filter Before Synthesizing:** Dumping all retrieved snippets straight into the final prompt erases the gains; enforce an explicit relevance threshold in Step 2 to strip out false positives before synthesis.


* **Guard Against Tunnel Vision:** Because static scoping can miss indirectly coupled files, always include `ALTERNATIVE_HYPOTHESES` and fix limitations in the synthesized output so the execution agent does not anchor blindly on a wrong file hint.


* **Split Model Sizing Asymmetrically:** Pair a strong model for the short upfront scoping/synthesis pass with a faster, cheaper model for the long multi-step execution loop—or use a cheap model for scoping if your execution agent is already frontier-grade.


### 3. Key notes

A "snippet" is not strictly a single method—it matches whichever AST node granularity Stage 1 selected from the Repo Graph: a **function/method**, an **entire class**, or a **whole file**.

For each selected target (up to 15), CodeScout slices out that exact AST block and runs a separate LLM call to assign a **Relevance Score** and extract four structured fields: `ROLE_IN_ISSUE`, `FIX_LOCATION_HINTS`, `EXPLORATION_INSIGHTS`, and `ALTERNATIVE_HYPOTHESES`. Anything below the `Relevance Threshold` gets dropped before Stage 3.

If Stage 1 selects an isolated `FUNCTION` target, Stage 2 **only** feeds that single function's code into the LLM—it does **not** automatically inline the bodies of local in-file helpers called inside it. Instead, the pipeline handles in-file helpers in three ways:

* **Bundling via Class or File Targets:** When logic is split across tightly coupled private methods, Stage 1 can select the enclosing `CLASS` or `FILE` node instead of a single function, pulling all in-file helpers into the same snippet automatically.
* **Separate Target Pickup:** Because TreeSitter parses every function in a file into the Repo Graph, Stage 1 can see the local helper in the graph and add it as its own target within the 15-target budget.
* **Forwarding via `EXPLORATION_INSIGHTS`:** When a function calls an unretrieved helper (like `_build_query()`), the Stage 2 LLM sees the call in the snippet body and logs it under `EXPLORATION_INSIGHTS`, which Stage 3 passes into the final prompt's `Classes, Functions to explore` section so the downstream agent opens that helper on its first `view` call.

**What happens if all 15 candidates are wrong:** Stage 2 reads the actual code snippets and drops anything below the **Relevance Threshold**, blocking completely irrelevant files from entering the final prompt. Because the downstream agent still keeps its normal bash and `grep` tools, it simply falls back to standard trial-and-error exploration—though a *partially* relevant wrong file slipping past the filter can still give the agent tunnel vision.

# TrajSpec
Preprocessing framework that turns underspecified bug reports into verified, repository-grounded specifications before a repair agent attempts to write a patch. Instead of trusting an initial agent run to fix the bug, it treats that run purely as an exploratory reconnaissance mission, cleans up its messy notes, and hands a fact-checked spec to the actual repair agent.

It operates in four distinct stages:

* **1. Unverified Trajectory Collection:** TrajSpec runs a preliminary coding agent on the raw bug report $b$ and pre-fix repository $R_c$. It discards any candidate patch the agent writes (assuming it could be wrong) and saves only the execution trajectory $\tau$—the ordered log of search commands, opened files, tool outputs, and evolving hypotheses.
* **2. Hierarchical Evidence Abstraction:** Because raw trajectories are bloated with dead ends and noise, TrajSpec extracts evidence covering three core repair dimensions (**failure mechanism**, **behavioral requirement**, and **implementation scope**) and structures it into a three-tier representation $M$: a high-level candidate interpretation, diagnostic relationships, and concrete repository observations.
* **3. Draft Specification Synthesis:** An LLM merges the original report $b$ with the structured evidence $M$ to generate a draft refined report $\hat{b}$.
* **4. Repository-Based Review:** Before the downstream repair agent sees anything, a verification pass cross-checks the draft $\hat{b}$ directly against the pre-fix codebase $R_c$ to strip out unsupported guesses, revise uncertain claims, and inject omitted source-code details—producing the final spec $\hat{b}_f$.

By separating noisy trial-and-error discovery from verified specification, TrajSpec prevents the downstream repair agent from wasting steps on wrong files or fixing symptoms instead of root causes.

# Combining TrajSpec and CodeScout
Running both tracks side-by-side is sound because they solve orthogonal gaps: your AST Repo Graph captures **structural mechanics** (exact call chains, imports, and symbol locations), while Sonnet's area guides capture **domain semantics** (business intent, implicit invariants, and design rationale that symbol names alone hide).

To combine them without redundant context or stale hallucinations, use your Repo Graph as the bridge between both pipelines:

1. **Restrict Sonnet Guides Strictly to Semantics:** Strip file trees, call flows, and dependency lists out of your Sonnet guides since your Repo Graph already tracks them. Have Sonnet document only **domain rules, invariants that must never break, and non-obvious side effects** per area.
2. **Use Track A (CodeScout) to Trigger Track B:** Run your CodeScout-style scoping and snippet relevance filter on the Repo Graph first to get your verified target files/symbols. Use those surviving file paths as lookup keys to fetch **only** the matching Sonnet area guides—avoiding a separate retrieval step.
3. **Apply TrajSpec's Distillation + Repo Review to the Guide Slice:** Before passing that guide text to Haiku, run a lightweight pass that:
* Extracts only the semantic rules relevant to the current task's failure mechanism and behavioral requirements, dropping unrelated notes from that area.
* Cross-checks every symbol or behavior mentioned in the guide against your live Repo Graph and source snippets, stripping out stale or unsupported claims.


4. **Merge into One Unified Spec for Haiku:** Combine Track A's code-level localization (`FIX_LOCATION_HINTS` and `ALTERNATIVE_HYPOTHESES`) with Track B's verified domain rules (`BEHAVIORAL_REQUIREMENTS`) into a single structured input prompt before Haiku starts editing.