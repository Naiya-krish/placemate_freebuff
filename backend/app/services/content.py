"""Curated seed content and content-gate helpers.

Rules honoured here:

* Questions are seeded as ``status="draft"`` and ``source="seed-placeholder"``
  so the content gate can list every unreviewed item. Admins mark the real,
  mentor-reviewed set to ``reviewed``; production scoring rounds only use those.
* Learning resources carry a source note and a review date, and the planner
  rejects any link that is not in the database.
* Nothing here invents student facts: this is role content, not personal data.
"""

from __future__ import annotations

from typing import Any

# --------------------------------------------------------------------------- #
# Question bank seed (roles x topics). Placeholders for mentors to replace.
# --------------------------------------------------------------------------- #
SEED_QUESTIONS: list[dict[str, Any]] = [
    # ---------------- general / project ----------------
    {
        "role": "general", "topic": "project", "difficulty": "medium",
        "prompt": "Walk me through the architecture of a project you built and the part you personally owned.",
        "ideal_answer": "Problem, users, components, data flow, your ownership and a measured outcome.",
        "key_points": ["problem", "architecture", "ownership", "trade-offs", "outcome"],
    },
    {
        "role": "general", "topic": "project", "difficulty": "hard",
        "prompt": "What is the hardest bug you have debugged in your project, and how did you isolate it?",
        "ideal_answer": "Reproduction, hypotheses, instrumentation, narrowing, fix and regression test.",
        "key_points": ["reproduction", "hypothesis", "instrumentation", "verification"],
    },
    {
        "role": "general", "topic": "project", "difficulty": "medium",
        "prompt": "What were the constraints on your project (time, data, hardware, users) and which did you design around?",
        "ideal_answer": "Names a concrete constraint and the trade-off it forced.",
        "key_points": ["constraint", "trade-off", "design choice"],
    },
    {
        "role": "general", "topic": "project", "difficulty": "medium",
        "prompt": "How would you measure whether your project succeeded, beyond 'it worked'?",
        "ideal_answer": "Names a metric, the baseline and how it was measured.",
        "key_points": ["metric", "baseline", "measurement"],
    },
    {
        "role": "general", "topic": "hr", "difficulty": "easy",
        "prompt": "Tell me about a time you disagreed with a teammate. How did you resolve it?",
        "ideal_answer": "Situation, the disagreement, how they found evidence, the resolution and outcome.",
        "key_points": ["situation", "evidence", "resolution", "outcome"],
    },
    {
        "role": "general", "topic": "hr", "difficulty": "medium",
        "prompt": "Describe a deadline you nearly missed. What did you change in how you work?",
        "ideal_answer": "Honest account plus a specific process change.",
        "key_points": ["honesty", "process change", "result"],
    },
    {
        "role": "general", "topic": "hr", "difficulty": "easy",
        "prompt": "Why this role, and what do you want to be known for in your first year?",
        "ideal_answer": "Motivation grounded in real learning, with a concrete first-year goal.",
        "key_points": ["motivation", "role knowledge", "goal"],
    },
    {
        "role": "general", "topic": "hr", "difficulty": "medium",
        "prompt": "Tell me about feedback that changed how you work.",
        "ideal_answer": "Specific feedback, what they changed, and the observable result.",
        "key_points": ["feedback", "change", "result"],
    },
    # ---------------- SWE technical ----------------
    {
        "role": "swe", "topic": "technical", "difficulty": "medium",
        "prompt": "Explain the difference between a process and a thread, with a real example.",
        "ideal_answer": "Memory and isolation, scheduling, communication and a concrete example.",
        "key_points": ["memory", "isolation", "scheduling", "example"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "medium",
        "prompt": "How would you design a rate limiter for a public API? Name the data structures.",
        "ideal_answer": "Token bucket or sliding window, per-key storage, distributed counter, failure mode.",
        "key_points": ["algorithm", "data structure", "distribution", "failure mode"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "medium",
        "prompt": "What happens between typing a URL and seeing the page? Where would you look first if it were slow?",
        "ideal_answer": "DNS, TCP/TLS, request, server work, rendering; names the measurement first.",
        "key_points": ["dns", "tls", "server", "render", "measurement"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "medium",
        "prompt": "How do you decide between SQL and NoSQL for a new service? Give a concrete trade-off.",
        "ideal_answer": "Access patterns first, then consistency, schema and scale; names a trade-off.",
        "key_points": ["access pattern", "consistency", "schema", "scale"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "medium",
        "prompt": "Explain database indexing, including when an index hurts performance.",
        "ideal_answer": "B-tree/btree+ structure, read versus write cost, selectivity.",
        "key_points": ["structure", "read cost", "write cost", "selectivity"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "hard",
        "prompt": "Explain how a hash map handles collisions and the complexity you rely on.",
        "ideal_answer": "Hashing, buckets, chaining or open addressing, expected O(1), worst case.",
        "key_points": ["hashing", "collision strategy", "complexity"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "hard",
        "prompt": "How would you make a checkout API idempotent under retries?",
        "ideal_answer": "Idempotency keys, server-side dedupe store, exactly-once side effects.",
        "key_points": ["idempotency key", "dedupe", "side effects"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "hard",
        "prompt": "Design a job queue for sending emails at scale. What breaks first?",
        "ideal_answer": "Brokers, retries with backoff, dead letters, idempotency, observability.",
        "key_points": ["broker", "retry", "dead letter", "idempotency", "observability"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "medium",
        "prompt": "How do you test a distributed system end to end without flaky tests?",
        "ideal_answer": "Deterministic clocks, fixtures, contract tests, isolated environments.",
        "key_points": ["determinism", "fixtures", "isolation"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "hard",
        "prompt": "What is the N+1 query problem, and how did you fix one?",
        "ideal_answer": "Explains the pattern, eager loading or batching, and measured effect.",
        "key_points": ["pattern", "eager loading", "measurement"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "medium",
        "prompt": "What does a database transaction guarantee, and where do you need one?",
        "ideal_answer": "ACID, isolation levels, example of a critical section.",
        "key_points": ["acid", "isolation", "example"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "medium",
        "prompt": "Explain concurrency and the race condition you have actually seen.",
        "ideal_answer": "Shared state, interleaving, a real example and the fix.",
        "key_points": ["shared state", "interleaving", "fix"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "easy",
        "prompt": "What is version control branching strategy you would use for a team of five, and why?",
        "ideal_answer": "A concrete strategy with review and release rules.",
        "key_points": ["strategy", "review", "release"],
    },
    # ---------------- Data / AI ----------------
    {
        "role": "data", "topic": "technical", "difficulty": "medium",
        "prompt": "How do you detect and handle missing data, and what does each choice cost you?",
        "ideal_answer": "Mechanism of missingness, deletion/imputation trade-offs, validation.",
        "key_points": ["mechanism", "imputation", "validation"],
    },
    {
        "role": "data", "topic": "technical", "difficulty": "hard",
        "prompt": "How do you detect data leakage in a machine-learning pipeline?",
        "ideal_answer": "Split discipline, temporal leakage, target leakage, feature audits.",
        "key_points": ["split discipline", "temporal", "target leakage"],
    },
    {
        "role": "data", "topic": "technical", "difficulty": "medium",
        "prompt": "Why is accuracy misleading on an imbalanced dataset, and what would you use instead?",
        "ideal_answer": "Class imbalance, precision/recall, F1, PR-AUC, cost of errors.",
        "key_points": ["imbalance", "precision/recall", "cost"],
    },
    {
        "role": "data", "topic": "technical", "difficulty": "medium",
        "prompt": "Explain bias and variance with an example from your own model.",
        "ideal_answer": "Definitions, observable symptoms and a mitigation they used.",
        "key_points": ["definitions", "symptoms", "mitigation"],
    },
    {
        "role": "data", "topic": "technical", "difficulty": "medium",
        "prompt": "What baseline would you beat before claiming a model works?",
        "ideal_answer": "A trivial or domain baseline and a metric comparison.",
        "key_points": ["baseline", "metric", "comparison"],
    },
    {
        "role": "data", "topic": "technical", "difficulty": "hard",
        "prompt": "What does a p-value tell you, and what does it not tell you?",
        "ideal_answer": "Probability under the null, not the probability the hypothesis is true.",
        "key_points": ["null hypothesis", "interpretation", "pitfalls"],
    },
    {
        "role": "data", "topic": "technical", "difficulty": "medium",
        "prompt": "How would you validate a model before deploying it to real users?",
        "ideal_answer": "Offline eval, shadow or A/B, monitoring and rollback.",
        "key_points": ["offline", "shadow", "monitoring", "rollback"],
    },
    {
        "role": "data", "topic": "technical", "difficulty": "medium",
        "prompt": "Write the SQL to find the top 5 students by average interview score.",
        "ideal_answer": "JOIN, GROUP BY, AVG, ORDER BY DESC, LIMIT.",
        "key_points": ["join", "group by", "aggregate", "order", "limit"],
    },
    {
        "role": "data", "topic": "technical", "difficulty": "medium",
        "prompt": "Explain the difference between a left join and an inner join with an example.",
        "ideal_answer": "Row retention rule plus a concrete example.",
        "key_points": ["retention", "example", "null handling"],
    },
    {
        "role": "data", "topic": "technical", "difficulty": "hard",
        "prompt": "How do you explain a model's decision to a non-technical stakeholder?",
        "ideal_answer": "Feature importance or counterfactual, calibrated language, caveats.",
        "key_points": ["explanation", "calibration", "caveats"],
    },
    {
        "role": "data", "topic": "project", "difficulty": "medium",
        "prompt": "Describe a dataset you worked with: how did you clean it and validate the result?",
        "ideal_answer": "Source, schema, missing values, leakage checks, split and baseline.",
        "key_points": ["data quality", "leakage", "validation", "baseline"],
    },
    # ---------------- Core electronics ----------------
    {
        "role": "core", "topic": "technical", "difficulty": "medium",
        "prompt": "What are setup and hold time, and what happens when either is violated?",
        "ideal_answer": "Definitions relative to the clock edge and the failure mode.",
        "key_points": ["definitions", "clock edge", "failure"],
    },
    {
        "role": "core", "topic": "technical", "difficulty": "medium",
        "prompt": "Compare static and dynamic power in a chip; which dominates and why?",
        "ideal_answer": "Formulas, scaling, modern process behaviour.",
        "key_points": ["static", "dynamic", "scaling"],
    },
    {
        "role": "core", "topic": "technical", "difficulty": "medium",
        "prompt": "How does a flip-flop differ from a latch, and where would you use each?",
        "ideal_answer": "Level versus edge sensitivity and a usage example.",
        "key_points": ["level", "edge", "usage"],
    },
    {
        "role": "core", "topic": "technical", "difficulty": "hard",
        "prompt": "How do you debug a board that boots but hangs after ten seconds?",
        "ideal_answer": "Instrumentation, logs, power and timing checks, bisecting the boot.",
        "key_points": ["instrumentation", "logs", "bisect"],
    },
    {
        "role": "core", "topic": "technical", "difficulty": "medium",
        "prompt": "What is a race condition in firmware, and how do you prevent one?",
        "ideal_answer": "Interrupt/ISR interaction and the mitigation (critical section, atomics).",
        "key_points": ["interrupt", "critical section", "atomics"],
    },
    {
        "role": "core", "topic": "technical", "difficulty": "medium",
        "prompt": "Compare interrupt-driven and polling designs for a sensor loop.",
        "ideal_answer": "Latency, CPU usage, power, and a concrete choice for a use case.",
        "key_points": ["latency", "cpu", "power", "choice"],
    },
    {
        "role": "core", "topic": "technical", "difficulty": "medium",
        "prompt": "Explain what a finite state machine is and sketch one for a vending machine.",
        "ideal_answer": "States, transitions, inputs/outputs and the sketch.",
        "key_points": ["states", "transitions", "outputs"],
    },
    {
        "role": "core", "topic": "project", "difficulty": "medium",
        "prompt": "What verification did you run on your hardware or design project?",
        "ideal_answer": "Testbench/cases, coverage, and what a failure looked like.",
        "key_points": ["testbench", "coverage", "failure"],
    },
    # ---------------- Product ----------------
    {
        "role": "product", "topic": "technical", "difficulty": "medium",
        "prompt": "How would you prioritise three features with one engineer for one sprint?",
        "ideal_answer": "Impact, effort, risk and evidence; a stated decision and trade-off.",
        "key_points": ["impact", "effort", "evidence", "decision"],
    },
    {
        "role": "product", "topic": "technical", "difficulty": "medium",
        "prompt": "How do you measure success for a feature after launch?",
        "ideal_answer": "Metric, guardrail metric, cohort and time window.",
        "key_points": ["metric", "guardrail", "window"],
    },
    {
        "role": "product", "topic": "project", "difficulty": "medium",
        "prompt": "Tell me about a product you used and would improve, and how you would validate the change.",
        "ideal_answer": "Observed problem, hypothesis, experiment, success metric.",
        "key_points": ["problem", "hypothesis", "experiment", "metric"],
    },
    # ---------------- IT services pivot ----------------
    {
        "role": "swe", "topic": "technical", "difficulty": "easy",
        "prompt": "Write the SQL to list students with more than three completed interviews.",
        "ideal_answer": "GROUP BY with HAVING COUNT.",
        "key_points": ["group by", "having", "count"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "easy",
        "prompt": "What is a Python function? Show one you have written.",
        "ideal_answer": "Definition, parameters, return and a concrete example.",
        "key_points": ["definition", "parameters", "example"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "easy",
        "prompt": "Explain the difference between a list and a dictionary in Python.",
        "ideal_answer": "Ordering, indexing, lookup complexity and use case.",
        "key_points": ["ordering", "complexity", "use case"],
    },
    {
        "role": "general", "topic": "hr", "difficulty": "medium",
        "prompt": "Why are you moving from a core engineering branch into IT, and what transferable skills do you bring?",
        "ideal_answer": "Honest reason plus evidence of transferable skills.",
        "key_points": ["reason", "transferable skill", "evidence"],
    },
    {
        "role": "general", "topic": "hr", "difficulty": "easy",
        "prompt": "How do you prepare for an aptitude test?",
        "ideal_answer": "A concrete study plan and practice evidence.",
        "key_points": ["plan", "practice"],
    },
    # ---------------- Aptitude-adjacent technical ----------------
    {
        "role": "general", "topic": "technical", "difficulty": "easy",
        "prompt": "A train travels 120 km in 2 hours. What is its speed, and what would double if the time halved?",
        "ideal_answer": "60 km/h; the speed doubles at constant distance.",
        "key_points": ["speed", "proportionality"],
    },
    {
        "role": "general", "topic": "technical", "difficulty": "medium",
        "prompt": "If a product costs 800 and is discounted 25%, what is the final price and the percentage saved?",
        "ideal_answer": "600; 25% saved.",
        "key_points": ["percentage", "calculation"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "hard",
        "prompt": "How would you design a notification service that must not send duplicates?",
        "ideal_answer": "Idempotency, dedupe window, outbox pattern, retries.",
        "key_points": ["idempotency", "dedupe", "outbox", "retry"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "hard",
        "prompt": "How do you debug a memory leak in a long-running service?",
        "ideal_answer": "Profiling, heap snapshots, reproduction, fix and monitoring.",
        "key_points": ["profiling", "snapshot", "reproduction", "monitoring"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "medium",
        "prompt": "What is caching, and when does a cache make things worse?",
        "ideal_answer": "Hit rate, invalidation cost, staleness and thundering herd.",
        "key_points": ["hit rate", "invalidation", "staleness"],
    },
    {
        "role": "swe", "topic": "technical", "difficulty": "medium",
        "prompt": "Explain a CI/CD pipeline you would set up for a small team.",
        "ideal_answer": "Lint, tests, build, scan, staging, manual approval, rollback.",
        "key_points": ["lint", "tests", "build", "rollback"],
    },
]

# --------------------------------------------------------------------------- #
# Learning resources (source note + review date required)
# --------------------------------------------------------------------------- #
SEED_RESOURCES: list[dict[str, Any]] = [
    {
        "skill": "python",
        "title": "Python official tutorial",
        "url": "https://docs.python.org/3/tutorial/",
        "kind": "docs",
        "minutes": 120,
        "source_note": "Official Python documentation (maintainers).",
    },
    {
        "skill": "sql",
        "title": "PostgreSQL tutorial",
        "url": "https://www.postgresql.org/docs/current/tutorial.html",
        "kind": "docs",
        "minutes": 90,
        "source_note": "Official PostgreSQL documentation.",
    },
    {
        "skill": "data-structures",
        "title": "OpenDSA data structures",
        "url": "https://opendsa-server.cs.vt.edu/",
        "kind": "course",
        "minutes": 240,
        "source_note": "Open textbook maintained by Virginia Tech.",
    },
    {
        "skill": "algorithms",
        "title": "CLRS companion notes (university course page)",
        "url": "https://ocw.mit.edu/",
        "kind": "course",
        "minutes": 180,
        "source_note": "MIT OpenCourseWare; verify the exact course page before use.",
    },
    {
        "skill": "statistics",
        "title": "Khan Academy statistics and probability",
        "url": "https://www.khanacademy.org/math/statistics-probability",
        "kind": "course",
        "minutes": 150,
        "source_note": "Khan Academy public course.",
    },
    {
        "skill": "machine-learning",
        "title": "scikit-learn user guide",
        "url": "https://scikit-learn.org/stable/user_guide.html",
        "kind": "docs",
        "minutes": 200,
        "source_note": "Official scikit-learn documentation.",
    },
    {
        "skill": "digital-design",
        "title": "Digital design primer",
        "url": "https://www.nand2tetris.org/",
        "kind": "course",
        "minutes": 200,
        "source_note": "Nand2Tetris public course.",
    },
    {
        "skill": "embedded-c",
        "title": "Embedded C best practices",
        "url": "https://barrgroup.com/embedded-systems/books/embedded-c-coding-standard",
        "kind": "article",
        "minutes": 60,
        "source_note": "Barr Group C coding standard (public).",
    },
    {
        "skill": "aptitude-quant",
        "title": "Quantitative aptitude practice set",
        "url": "https://www.indiabix.com/aptitude/questions-and-answers/",
        "kind": "practice",
        "minutes": 45,
        "source_note": "Public practice question bank; mentors should verify wording.",
    },
    {
        "skill": "communication",
        "title": "STAR method interview answers",
        "url": "https://www.themuse.com/advice/star-interview-method",
        "kind": "article",
        "minutes": 20,
        "source_note": "Public article explaining STAR; internal notes preferred.",
    },
    {
        "skill": "system-design",
        "title": "System design primer",
        "url": "https://github.com/donnemartin/system-design-primer",
        "kind": "repo",
        "minutes": 240,
        "source_note": "Open-source GitHub repository.",
    },
    {
        "skill": "testing",
        "title": "pytest documentation",
        "url": "https://docs.pytest.org/en/stable/",
        "kind": "docs",
        "minutes": 60,
        "source_note": "Official pytest documentation.",
    },
]

# --------------------------------------------------------------------------- #
# Role profiles and skill graphs for the roadmap engine
# --------------------------------------------------------------------------- #
SEED_ROLES: list[dict[str, Any]] = [
    {
        "slug": "software-developer",
        "name": "Software Developer",
        "role_code": "swe",
        "summary": "Build and operate backend or full-stack services.",
        "branches": ["CSE", "IT", "ISE", "MCA"],
        "skills": [
            {"slug": "python", "name": "Python", "level": 2, "importance": 1.0, "prereqs": []},
            {"slug": "data-structures", "name": "Data structures", "level": 2, "importance": 1.0, "prereqs": []},
            {"slug": "algorithms", "name": "Algorithms", "level": 3, "importance": 0.9, "prereqs": ["data-structures"]},
            {"slug": "sql", "name": "SQL", "level": 2, "importance": 0.9, "prereqs": []},
            {"slug": "testing", "name": "Testing", "level": 2, "importance": 0.8, "prereqs": ["python"]},
            {"slug": "system-design", "name": "System design", "level": 3, "importance": 0.85, "prereqs": ["algorithms", "sql"]},
            {"slug": "communication", "name": "Interview communication", "level": 1, "importance": 0.7, "prereqs": []},
        ],
    },
    {
        "slug": "data-analyst",
        "name": "Data Analyst",
        "role_code": "data",
        "summary": "Turn data into decisions with SQL, statistics and clear visuals.",
        "branches": ["CSE", "IT", "AIML", "Maths", "Commerce"],
        "skills": [
            {"slug": "sql", "name": "SQL", "level": 1, "importance": 1.0, "prereqs": []},
            {"slug": "statistics", "name": "Statistics", "level": 2, "importance": 0.95, "prereqs": []},
            {"slug": "python", "name": "Python", "level": 2, "importance": 0.85, "prereqs": []},
            {"slug": "machine-learning", "name": "Machine learning basics", "level": 3, "importance": 0.7, "prereqs": ["statistics", "python"]},
            {"slug": "visualisation", "name": "Data visualisation", "level": 2, "importance": 0.7, "prereqs": ["sql"]},
            {"slug": "communication", "name": "Stakeholder communication", "level": 1, "importance": 0.8, "prereqs": []},
        ],
    },
    {
        "slug": "embedded-engineer",
        "name": "Embedded Engineer",
        "role_code": "core",
        "summary": "Write firmware close to the hardware and debug real boards.",
        "branches": ["ECE", "EEE", "Mechatronics"],
        "skills": [
            {"slug": "embedded-c", "name": "Embedded C", "level": 1, "importance": 1.0, "prereqs": []},
            {"slug": "digital-design", "name": "Digital design", "level": 2, "importance": 0.9, "prereqs": []},
            {"slug": "microcontrollers", "name": "Microcontrollers", "level": 2, "importance": 0.95, "prereqs": ["embedded-c"]},
            {"slug": "rtos", "name": "RTOS concepts", "level": 3, "importance": 0.8, "prereqs": ["microcontrollers"]},
            {"slug": "testing", "name": "Hardware testing", "level": 2, "importance": 0.7, "prereqs": ["microcontrollers"]},
            {"slug": "communication", "name": "Interview communication", "level": 1, "importance": 0.6, "prereqs": []},
        ],
    },
    {
        "slug": "vlsi-engineer",
        "name": "VLSI Engineer",
        "role_code": "core",
        "summary": "Design and verify digital circuits under real timing and power budgets.",
        "branches": ["ECE", "EEE"],
        "skills": [
            {"slug": "digital-design", "name": "Digital design", "level": 1, "importance": 1.0, "prereqs": []},
            {"slug": "verilog", "name": "Verilog / HDL", "level": 2, "importance": 0.95, "prereqs": ["digital-design"]},
            {"slug": "timing", "name": "Static timing analysis", "level": 3, "importance": 0.9, "prereqs": ["verilog"]},
            {"slug": "verification", "name": "Functional verification", "level": 3, "importance": 0.85, "prereqs": ["verilog"]},
            {"slug": "low-power", "name": "Low-power design", "level": 4, "importance": 0.6, "prereqs": ["timing"]},
            {"slug": "communication", "name": "Interview communication", "level": 1, "importance": 0.6, "prereqs": []},
        ],
    },
    {
        "slug": "it-services-fresher",
        "name": "IT Services Fresher",
        "role_code": "swe",
        "summary": "Aptitude, basic programming and SQL for service-company hiring.",
        "branches": ["MECH", "CIVIL", "CHEM", "others"],
        "skills": [
            {"slug": "aptitude-quant", "name": "Quantitative aptitude", "level": 1, "importance": 1.0, "prereqs": []},
            {"slug": "python", "name": "Programming basics (Python)", "level": 1, "importance": 0.9, "prereqs": []},
            {"slug": "sql", "name": "SQL basics", "level": 1, "importance": 0.85, "prereqs": []},
            {"slug": "communication", "name": "Interview communication", "level": 1, "importance": 0.9, "prereqs": []},
            {"slug": "logical-reasoning", "name": "Logical reasoning", "level": 1, "importance": 0.8, "prereqs": ["aptitude-quant"]},
        ],
    },
]

SEED_APTITUDE: list[dict[str, Any]] = [
    {
        "section": "quantitative", "topic": "percentages", "difficulty": "easy",
        "stem": "A shirt costs 800 and is discounted 25%. What is the final price?",
        "options": ["640", "600", "560", "700"], "answer_index": 1,
        "explanation": "25% of 800 is 200, so 800 - 200 = 600.",
    },
    {
        "section": "quantitative", "topic": "time-speed-distance", "difficulty": "easy",
        "stem": "A train covers 120 km in 2 hours. What is its average speed in km/h?",
        "options": ["50", "55", "60", "65"], "answer_index": 2,
        "explanation": "Speed = distance / time = 120 / 2 = 60 km/h.",
    },
    {
        "section": "quantitative", "topic": "ratios", "difficulty": "medium",
        "stem": "Two numbers are in the ratio 3:5 and their sum is 64. What is the larger number?",
        "options": ["24", "32", "40", "48"], "answer_index": 2,
        "explanation": "3+5=8 parts, 64/8=8 per part, larger = 5*8 = 40.",
    },
    {
        "section": "quantitative", "topic": "averages", "difficulty": "medium",
        "stem": "The average of 5 numbers is 20. If one number is removed the average becomes 18. Which number was removed?",
        "options": ["24", "26", "28", "30"], "answer_index": 2,
        "explanation": "Sum = 100, new sum = 72, removed = 28.",
    },
    {
        "section": "logical", "topic": "series", "difficulty": "easy",
        "stem": "Find the next number: 2, 6, 12, 20, 30, ?",
        "options": ["36", "40", "42", "44"], "answer_index": 2,
        "explanation": "Differences are 4, 6, 8, 10 so the next is 12: 30 + 12 = 42.",
    },
    {
        "section": "logical", "topic": "coding-decoding", "difficulty": "medium",
        "stem": "If CAT = 3120, what is DOG using the same rule?",
        "options": ["4157", "4158", "4159", "4160"], "answer_index": 0,
        "explanation": "Letters map to positions: D=4, O=15, G=7 → 4157.",
    },
    {
        "section": "verbal", "topic": "vocabulary", "difficulty": "easy",
        "stem": "Choose the synonym of 'concise'.",
        "options": ["Lengthy", "Brief", "Vague", "Complex"], "answer_index": 1,
        "explanation": "Concise means brief and to the point.",
    },
    {
        "section": "verbal", "topic": "grammar", "difficulty": "medium",
        "stem": "Choose the correct sentence.",
        "options": [
            "Neither of the students have submitted their resume.",
            "Neither of the students has submitted their resume.",
            "Neither of the student has submitted their resume.",
            "Neither of the students has submitted its resume.",
        ],
        "answer_index": 1,
        "explanation": "'Neither' is singular, so 'has' is correct.",
    },
    {
        "section": "quantitative", "topic": "profit-loss", "difficulty": "medium",
        "stem": "An item bought for 500 is sold at a 20% profit. What is the selling price?",
        "options": ["550", "600", "620", "650"], "answer_index": 1,
        "explanation": "20% of 500 is 100, so 600.",
    },
    {
        "section": "quantitative", "topic": "probability", "difficulty": "hard",
        "stem": "A fair die is rolled twice. What is the probability that both rolls are even?",
        "options": ["1/4", "1/3", "1/2", "1/6"], "answer_index": 0,
        "explanation": "3/6 * 3/6 = 1/4.",
    },
    {
        "section": "logical", "topic": "syllogism", "difficulty": "medium",
        "stem": "All engineers are graduates. Some graduates are mentors. Which statement must be true?",
        "options": [
            "All mentors are engineers.",
            "Some engineers are mentors.",
            "All engineers are graduates.",
            "No engineer is a mentor.",
        ],
        "answer_index": 2,
        "explanation": "The first premise is restated; the others are not guaranteed.",
    },
    {
        "section": "verbal", "topic": "reading", "difficulty": "medium",
        "stem": "A passage states that 'the policy improved retention'. Which inference is safest?",
        "options": [
            "Retention improved after the policy.",
            "The policy was the only cause.",
            "Retention fell before the policy.",
            "Students disliked the policy.",
        ],
        "answer_index": 0,
        "explanation": "Only the correlation stated is safe; causation is not claimed.",
    },
]

SEED_CODING: list[dict[str, Any]] = [
    {
        "slug": "two-sum",
        "title": "Two Sum",
        "statement": "Given a list of integers and a target, return indices of two numbers that add to the target.",
        "topic": "arrays",
        "difficulty": "easy",
        "starter_code": {
            "python": "def two_sum(nums, target):\n    # return a list of two indices\n    pass\n",
            "java": "class Solution { int[] twoSum(int[] nums, int target) { return new int[]{}; } }",
            "cpp": "#include <vector>\nstd::vector<int> twoSum(std::vector<int>& nums, int target) { return {}; }",
        },
        "tests": [
            {"stdin": "[2,7,11,15]\n9", "expected_stdout": "[0,1]", "hidden": False},
            {"stdin": "[3,2,4]\n6", "expected_stdout": "[1,2]", "hidden": True},
        ],
    },
    {
        "slug": "reverse-string",
        "title": "Reverse a string",
        "statement": "Reverse the characters of the input string.",
        "topic": "strings",
        "difficulty": "easy",
        "starter_code": {
            "python": "def reverse_string(s):\n    pass\n",
            "java": "class Solution { String reverseString(String s) { return s; } }",
            "cpp": "#include <string>\nstd::string reverseString(std::string s) { return s; }",
        },
        "tests": [
            {"stdin": "hello", "expected_stdout": "olleh", "hidden": False},
            {"stdin": "PlaceMate", "expected_stdout": "etaMecalp", "hidden": True},
        ],
    },
    {
        "slug": "valid-parentheses",
        "title": "Valid parentheses",
        "statement": "Given a string of brackets, decide if it is valid.",
        "topic": "stacks",
        "difficulty": "medium",
        "starter_code": {
            "python": "def is_valid(s):\n    pass\n",
            "java": "class Solution { boolean isValid(String s) { return false; } }",
            "cpp": "#include <string>\nbool isValid(std::string s) { return false; }",
        },
        "tests": [
            {"stdin": "()[]{}", "expected_stdout": "true", "hidden": False},
            {"stdin": "(]", "expected_stdout": "false", "hidden": True},
        ],
    },
    {
        "slug": "max-subarray",
        "title": "Maximum subarray sum",
        "statement": "Return the largest sum of a contiguous subarray.",
        "topic": "dp",
        "difficulty": "medium",
        "starter_code": {
            "python": "def max_subarray(nums):\n    pass\n",
            "java": "class Solution { int maxSubArray(int[] nums) { return 0; } }",
            "cpp": "#include <vector>\nint maxSubArray(std::vector<int>& nums) { return 0; }",
        },
        "tests": [
            {"stdin": "[-2,1,-3,4,-1,2,1,-5,4]", "expected_stdout": "6", "hidden": False},
            {"stdin": "[-1]", "expected_stdout": "-1", "hidden": True},
        ],
    },
]

SEED_GD_TOPICS: list[dict[str, Any]] = [
    {
        "title": "Should colleges give credit for online certifications?",
        "prompt": "Discuss whether industry certifications should count toward graduation credit.",
        "category": "education",
        "stances": [
            {"name": "Ananya", "stance": "supports certification credit"},
            {"name": "Rahul", "stance": "worries certifications are shallow"},
            {"name": "Meera", "stance": "wants a hybrid: credit only with a project"},
        ],
    },
    {
        "title": "Is remote work good for early-career engineers?",
        "prompt": "Weigh the learning benefits of in-office mentorship against remote flexibility.",
        "category": "work",
        "stances": [
            {"name": "Ananya", "stance": "prefers hybrid for learning"},
            {"name": "Rahul", "stance": "believes remote limits mentorship"},
            {"name": "Meera", "stance": "argues remote is more equitable"},
        ],
    },
    {
        "title": "Should AI tools be allowed in coding interviews?",
        "prompt": "Discuss whether candidates should use AI assistants during technical interviews.",
        "category": "technology",
        "stances": [
            {"name": "Ananya", "stance": "allows AI with an explanation round"},
            {"name": "Rahul", "stance": "bans AI in interviews"},
            {"name": "Meera", "stance": "wants a separate problem-solving format"},
        ],
    },
    {
        "title": "Startup versus large company for a first job",
        "prompt": "Which gives a fresher a better start, and why?",
        "category": "career",
        "stances": [
            {"name": "Ananya", "stance": "favours startups for breadth"},
            {"name": "Rahul", "stance": "favours large companies for structure"},
            {"name": "Meera", "stance": "says it depends on mentorship quality"},
        ],
    },
]

SEED_ANCHORS: dict[str, list[dict[str, Any]]] = {
    "technical_correctness": [
        {"level": 3, "example": "An index makes queries faster.", "rationale": "True but no mechanism."},
        {"level": 6, "example": "A B-tree index speeds reads and slows writes because each insert maintains the tree.", "rationale": "Mechanism and trade-off."},
        {"level": 9, "example": "A B-tree index turns a table scan into O(log n) reads but every insert pays tree maintenance, so write-heavy tables and low-selectivity columns lose more than they gain.", "rationale": "Mechanism, complexity, failure mode."},
    ],
    "project_understanding": [
        {"level": 3, "example": "I built a ride-sharing app.", "rationale": "Feature list only."},
        {"level": 6, "example": "I chose PostgreSQL because the trip data was relational and joined often.", "rationale": "One design choice with a reason."},
        {"level": 9, "example": "We modelled trips in PostgreSQL because joins dominated; Redis cached the hot read path and cut p95 from 420ms to 260ms; on-call was the trade-off we accepted.", "rationale": "Data model, metric, trade-off."},
    ],
    "problem_solving": [
        {"level": 3, "example": "It was slow so I added a cache.", "rationale": "Fix without diagnosis."},
        {"level": 6, "example": "I profiled, found the join, added an index and re-measured.", "rationale": "Measure, fix, verify."},
        {"level": 9, "example": "I reproduced under load, compared an index against a cache, measured each, chose the cache for read-heavy traffic and added an alert.", "rationale": "Reproduce, compare alternatives, prevent recurrence."},
    ],
    "communication": [
        {"level": 3, "example": "Long answer that never returns to the question.", "rationale": "Does not answer."},
        {"level": 6, "example": "Clear context, action and result in about a minute.", "rationale": "Structured and on-topic."},
        {"level": 9, "example": "Answers in the interviewer's vocabulary, checks understanding, and adjusts when probed.", "rationale": "Adapts."},
    ],
    "role_fit": [
        {"level": 3, "example": "Generic motivation copy-pasted from a template.", "rationale": "No role knowledge."},
        {"level": 6, "example": "Links a real project to one responsibility in the role.", "rationale": "Relevant evidence."},
        {"level": 9, "example": "Connects three responsibilities to concrete evidence and names what they want to learn first.", "rationale": "Evidence plus judgement."},
    ],
}
