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


# Found in the Middle: Permutation Self-Consistency

Shuffle the list several times, pick or rank each time, then combine the results. It gave big gains, especially for smaller models (34–52% for Mistral).
This is the cheap fix for your re-sampling idea: when you re-sample, shuffle the candidates as well.
Strip any label and only kept the entire answer as options to pick from.

# Doc2Query
The classic fix for word mismatch: for each indexed item, generate the questions it could answer, and add them to the index. This improves recall even with plain BM25.
Directly applicable: for each member, generate the ticket-style phrases that would refer to it.
But choosing and keeping which phrases that useful to the member/index is a problem. Could add another step of validating. 

# Doc2Query++
In setup—using an AST Repo Graph, Sonnet area guides, and lexical or LLM routing without embeddings—**Doc2Query++** acts as an offline indexing upgrade that bridges the vocabulary gap between symptom-heavy bug tickets and code-heavy modules.

Standard Doc2Query prompts an LLM to generate synthetic search queries per document, which often produces repetitive queries covering only the main function while missing edge cases. Doc2Query++ fixes this through three steps adapted to your pipeline:

* **Treat Code Units as Subtopics (Skipping BERTopic):** The paper uses BERTopic embeddings to uncover every subtopic inside a document; without embeddings, your AST functions or individual Sonnet guide rules already serve as explicit subtopics so nothing gets skipped.
* **Keyword-Anchored Query Generation:** Pull the exact symbol names, error states, and domain terms from each code block or guide rule, then have Sonnet generate 1–2 symptom-based bug questions per item using those terms—ensuring full coverage across the module without hallucinated identifiers.
* **Direct Index Appending (Skipping Dual-Index Fusion):** Dual-Index Fusion exists only to prevent synthetic queries from diluting dense vector embeddings; for sparse/BM25 search or text-based LLM routing, you simply append the generated symptom queries directly onto each Repo Graph node or Sonnet Routing Index entry offline.

At runtime, vague user tickets match those pre-generated symptom phrases directly, routing the right Repo Graph nodes and Sonnet guide sections to Haiku without risking online query hallucinations.

# LLM Agents Improve Semantic Code Search (RepoRift)
introduces the **RepoRift** architecture to solve the vocabulary mismatch between vague natural-language queries and source code.

### What It Is

Instead of passing a raw query straight into a code search engine, RepoRift splits the repository into a set of functions ($Y$) and classes ($Z$) and runs a two-stage pipeline:

* **Stage 1 — Agentic Information Injection:** A CrewAI research agent (powered by GPT-4) takes the raw query $Q$ and target repository context $D$, performs up to two targeted web lookups if needed, and rewrites $Q$ into a technically enriched, repository-grounded prompt $A$ without drifting off topic.
* **Stage 2 — Multi-Stream Ensemble Retrieval:** Because a single search query often misses multi-part implementations, RepoRift runs three parallel embedding comparisons that each vote for top candidates:
* **Stream 1 (Direct Query Match):** Compares the embedding of the augmented prompt $A$ directly against all function embeddings in $Y$.
* **Stream 2 (Hypothetical Code Match):** Prompts `gpt-3.5-turbo` to generate a full candidate code snippet $C$ from $A$ (with a verification pass), embeds $C$, and retrieves the top matches across both functions ($Y$) and classes ($Z$).
* **Stream 3 (Component Decomposition):** Splits the generated code $C$ into individual sub-functions $\{C_1, \dots, C_p\}$, embeds each function separately, and retrieves the closest matching real function in $Y$ for every piece.

### How It Fits Your Setup

Because you do not use vector embeddings, you drop RepoRift's cosine-similarity math and adapt its **grounded query enrichment + decomposed code sketching** as a lexical/AST retrieval front end before your CodeScout relevance gate and TrajSpec fact-check pass:

* **Replace Web RAG with Your Sonnet Routing Index (Stage 1):** Instead of searching the public internet, feed the raw ticket alongside your compact **Sonnet Routing Index** into a fast pre-pass. Have it translate vague user symptoms into your repository's actual domain terms, then match that rewritten query lexically against your **Doc2Query++** offline symptom index.
* **Replace Whole-Snippet Embedding with AST Symbol Decomposition (Streams 2 & 3):** Prompt an LLM to write a short, throwaway pseudocode sketch of the expected fix, extract the individual function names, class names, and operations from that sketch, and run parallel exact/fuzzy lookups against your **AST Repo Graph** (`search_function`, `search_class`) for each piece instead of a single broad search.
* **Merge by Candidate Voting Before Verification:** Rank files and symbols by how often they appear across both your **rewritten symptom search** and your **decomposed sketch lookups**, then feed only those top-voted candidates into your **CodeScout relevance filter** and **TrajSpec repo fact-check** so Haiku only sees verified code.

# Rewriting the Code
fixes a simple mismatch in keyword/BM25 code search: when an LLM generates hypothetical code from a bug ticket, it writes generic textbook variable names (`get_user_data`), whereas your actual repository uses project-specific naming (`fetchAccountDTO`). Because the surface coding styles clash, lexical search misses the match.

ReCo solves this by translating **both** the query and your repository code into the **same LLM coding style** so they meet in the middle:

* **Query Side (Online):** Prompt an LLM to write a short exemplar code snippet based on the user's bug ticket, then combine it with the original ticket keywords.
* **Codebase Side (Offline):** Summarize each real repository function into plain English, then regenerate a parallel code snippet from that summary using the **exact same prompt** used on the query side.
* **Lexical Matching (BM25):** Append the regenerated snippet onto the real function in your search index (repeating the original code/query text several times so real symbols still dominate), then run standard BM25 keyword search.

### How It Fits Your Non-Embedding Setup

Because ReCo is built specifically for sparse BM25 search rather than vector embeddings, it plugs directly into your front-end retrieval before CodeScout filtering and TrajSpec fact-checking:

1. **Selective Offline Indexing:** Running two LLM calls on every function in a large repo is wasteful. Instead, use your AST Repo Graph and Sonnet area guides to identify high-centrality functions, run ReCo's `summarize -> regenerate` step only on those targets, and store the normalized code alongside their Repo Graph search text.
2. **Style-Matched Ticket Expansion:** When a ticket arrives, generate a brief hypothetical fix snippet using the **exact same prompt template** used offline, concatenate it with the raw ticket (upweighted), and query your BM25 index.
3. **Feed Into Your Existing Verification Pipeline:** Take the top candidate functions returned by that style-matched search and pass them through your **CodeScout relevance gate** and **TrajSpec repo fact-check** so Haiku only sees verified, real repository code.

# Code-Craft Hierarchical Code Graph Summarization (HCGS)
fix a blind spot in function-level code retrieval: summarizing a high-level orchestrator function in isolation misses what its underlying helper functions actually do.

### What It Is

Instead of indexing isolated functions, Code-Craft propagates semantic context upward through the call graph in four steps:

* **Language-Agnostic Call Graph:** Uses the Language Server Protocol (LSP) to extract functions, classes, and call edges across languages without writing custom AST parsers.
* **Dependency Level Sorting:** Organizes the call graph into topological levels (breaking cycles where needed)—Level 0 holds leaf functions with zero internal calls, Level 1 holds functions that only call Level 0, and so on.
* **Parallel Bottom-Up Summarization:** Processes one level at a time, running all independent nodes inside a level in parallel (using Claude 3.5 Haiku in the paper). Each function is summarized from both its own source code **and the already-cached structured summaries of its child functions**, capturing both implementation details and dependency behavior.
* **Context Graph Rehydration:** At query time, once initial functions are retrieved, a Context Graph Engine expands them into a connected subgraph of related callers/callees and scores node importance before returning the final context.

### How It Fits Your Setup

Although Code-Craft stores its final summaries in a vector database, its **bottom-up summarization** and **subgraph rehydration** plug directly into your non-embedding architecture and upgrade how your Sonnet guides are generated:

* **Bottom-Up Guide Generation (Haiku Leaves -> Sonnet Orchestrators):** Instead of having Sonnet read raw files flatly to write area guides, sort your **AST Repo Graph** into dependency levels. Run cheap parallel Haiku passes on Level 0 leaf functions first, then pass those child summaries upward when Sonnet writes higher-level module guides—so high-level routing docs accurately reflect deep helper behavior.
* **Richer Lexical & Routing Matching:** Because parent summaries inherit the domain terms, side effects, and failure states of every function they call, placing them in your **Sonnet Routing Index** or BM25 search lets a bug ticket match the right entry point even when the bug symptom originates three calls deep.
* **AST Subgraph Rehydration Before Fact-Checking:** Once your lexical/AST lookup flags a candidate function, borrow Code-Craft's **Context Graph Engine** idea to pull its immediate 1-hop callers and callees from your AST Repo Graph, then pass that compact subgraph through your **CodeScout relevance filter** and **TrajSpec fact-check** before Haiku writes the patch.

# Analyzing the Performance of Large Language Models on Code Summarization
nvestigates *why* LLMs (such as Llama 2, PaLM 2, and CodeT5) score well on code summarization benchmarks—and exposes a major failure mode: **LLMs rely heavily on copying surface tokens, especially function names, rather than understanding program execution.**

### What It Is

After stripping inline comments from CodeXGLUE Python functions so models are forced to read raw code, the authors test what LLMs actually use to generate summaries:

* **The Token-Copying Shortcut:** High benchmark scores are largely driven by string overlap between identifiers in the code and words in the target docstring. Models routinely copy subword tokens straight from the function header to generate plausible summaries without tracing the logic.
* **Four Code Perturbation Tests:**
* **Obfuscated Function Names** (`a -> b`, `b -> c`): Masking descriptive function names causes a sharp drop in summary quality, proving models use function names as their primary crutch.
* **Adversarial Function Names** (replacing the name with an unrelated function's name): **Every model gets misled**—summarizing what the fake name implies rather than what the function body actually executes.
* **No Function Body** (signature and arguments only): Models still achieve high similarity scores with zero implementation code, confirming they frequently guess behavior from the signature alone.
* **No Code Structure** (removing `if`, `return`, operators, and delimiters): Smaller models like CodeT5 barely degrade because they ignore control flow; larger LLMs drop more, showing greater sensitivity to syntax, yet still fail under adversarial names.


* **Metric Blindness:** Automated metrics (BLEU, ROUGE-L, METEOR, BERTScore) correlate tightly with each other and reward surface keyword copying rather than behavioral fidelity.

### How It Fits Your Setup

This paper directly highlights a silent failure risk in your **Code-Craft bottom-up summarization**, **Sonnet guide generation**, and **TrajSpec fact-checking**—especially when using a smaller model like Haiku to summarize leaf functions:

1. **Force Execution-Grounded Prompts for Haiku Leaf Summaries:** In legacy or refactored codebases, function names are often vague (`handleUpdate`) or stale (`validateUser` when it actually mutates session state). Per the paper's findings, Haiku will trust the name and hallucinate matching behavior. Prompt Haiku to explicitly trace **control flow, state mutations, callee side effects, and error paths** from the function body—and flag when a function's name contradicts its body.
2. **Ground Doc2Query++ and ReCo in Callee Behavior, Not Signatures:** If you generate offline symptom queries (Doc2Query++) or style-normalized code (ReCo) from a poorly named function, the LLM will anchor on the misleading identifier. Always pass the **Code-Craft bottom-up callee summaries** alongside the function body during offline expansion so generated queries reflect real runtime behavior.
3. **Make Control-Flow Verification Mandatory in TrajSpec:** Because LLMs infer false intent from identifier names, your **TrajSpec fact-check pass** must verify every claim in a Sonnet guide against concrete AST statements (actual branches, exceptions thrown, and real callees) rather than accepting explanations inferred from symbol names.