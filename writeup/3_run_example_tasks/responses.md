# Section 3: Run Example Tasks

## 3.1 Task 1: HumanEval

**Problem 3 (`run-example-task`)**

1. Which files are available to the agent while it works, and which files become available only during verification? Why does this separation matter?

   While working, the agent can see the instruction and the starter file `/app/humaneval_0.py`. The test files, `test.sh` and `test_outputs.py`, are added to the container only during verification, and the reference solution is used only by the oracle. This separation matters because an agent that could see the tests could cheat, for example by hard-coding the expected outputs. The reward would then no longer show whether the agent can actually solve the task.

2. Run `uv run harbor run --help`. Name two agent scaffolds other than `oracle` and two environment backends other than Docker. What distinct role does each category play?

   Two agent scaffolds other than `oracle` are `claude-code` and `codex`, and two environment backends other than Docker are `e2b` and `gke`. The agent is the one that solves the task, and it can also be a custom agent loaded by its import path (`module.path:ClassName`). The environment backend provides the place where the task is carried out. The task stays separate from both: it is like the exam paper, while the agent is the test taker and the environment is the exam room.

3. Trace the verification process after the agent finishes: which file does Harbor execute, where do the private tests come from, and how is the final reward communicated back to Harbor?

   After the agent finishes, Harbor executes `test.sh`, which runs `test_outputs.py`. The private tests come from the task's own `tests/` directory, written by the task author, and Harbor copies them into `/tests/` in the container only for verification. If the tests pass, `test.sh` writes `1` to `/logs/verifier/reward.txt`, and otherwise it writes `0`. Harbor reads this file to get the reward, and then computes summary statistics such as the mean across trials.

**Problem 4 (`run-example-agent`)**

1. Summarize the agent's approach. Which files and commands did it use?

   The agent first read `/app/humaneval_0.py` with `cat` and explored the environment with `ls`, `pip list`, `git status`, and `find`. Before editing, it tried a sort-then-compare-neighbors solution with assertions in `python3 -c` and ran `python3 -m doctest` on the starter file. At step 10 it wrote that solution into `/app/humaneval_0.py` with a `cat <<'EOF'` heredoc. It then checked the result with doctests and extra edge cases, removed `__pycache__` with `rm`, and signaled completion with `echo`.

2. Identify one decision in the trajectory that helped or hurt the final result. Cite the relevant step.

   A helpful decision was at step 12, where the agent tested corner cases such as an empty list, a single element, negative numbers, and a difference exactly equal to the threshold. Regular cases show that the code works on typical inputs, while corner cases check whether it is robust. For example, `has_close_elements([1.0, 2.0], 1.0)` must return `False`, which would catch a mistaken use of `<=` instead of `<`. All checks passed, so the agent submitted with better evidence that its solution was correct.

3. Did the verifier reward accurately reflect the quality of the agent's solution? Why or why not?

   Only partly: the reward of 1.0 shows that the code returns correct results on the tests, but not whether the code is well written or robust. The agent's sort-then-compare-neighbors solution is correct and runs in O(n log n), faster than the O(n²) reference solution, yet the binary reward cannot tell the two apart. Also, at step 6 the agent wrote the same seven assertions as the hidden tests, in the same order, without having access to the test files. This suggests it had seen HumanEval during training, so the score may overstate its ability to solve new problems.

## 3.2 Task 2: SWE-bench Verified

**Problem 5 (`run-swebench-agent`)**

1. Summarize the agent's approach. How did it locate the relevant code, and what change did it make?

   The agent located the code with `find` (step 3), read it with `cat`, and used `git grep` to find the related tests. It then set up the right conda environment and reproduced the bug, confirming that both username validators accepted `"user\n"`. In `django/contrib/auth/validators.py`, it replaced `^[\w.@+-]+$` with `\A[\w.@+-]+\Z`, because `$` also matches before a trailing newline while `\Z` matches only at the true end of the string. It also added trailing-newline cases to `tests/auth_tests/test_validators.py` and ran the tests to verify the fix.

2. Identify one point where the agent used repository context that would not exist in a self-contained HumanEval task.

   At step 13, `git grep` showed that the database migration files under `django/contrib/auth/migrations/` also use these validators, so changing them could affect other parts of the repository. The agent therefore ran `makemigrations --check` at step 18, which reported `No changes detected`, meaning no new migration was needed. This works because the migrations refer to the validator class rather than storing its regex. A self-contained HumanEval function has no other files that depend on it.

3. Compare this trajectory with the HumanEval trajectory. What made this task more difficult to understand, modify, or verify?

   HumanEval involves one function in one file, whereas this task required understanding how a change fits into a whole repository and investigating enough before editing, so the trajectory grew from 16 to 46 steps. Running tests was harder because the agent first used the wrong Python environment (step 7) and had to find the `testbed` conda environment. Checking migrations first failed until it set `PYTHONPATH=tests` (steps 17–18), and its first edit to the test file failed because the target text did not match (step 37). Verification also meant running several existing test suites rather than a few assertions on a single function.

4. Did the final reward accurately reflect the quality of the agent's solution? Support your answer with evidence from the verifier logs.

   Mostly yes for this bug: the verifier restored the original test file before applying the official tests, both `test_ascii_validator` and `test_unicode_validator` with the new trailing-newline cases were `ok`, and the log ends with `Ran 22 tests` and `OK`. However, it ran only `auth_tests.test_validators`, not the whole repository, so the reward does not show that nothing else broke. The agent also ran the `auth_tests` and `validators` suites, but not every test in Django. In addition, the issue text already gave the replacement regex, so the score says little about whether the agent could have designed the fix itself.

## 3.3 Task 3: Terminal-Bench 2.1

**Problem 6 (`run-terminal-bench-agent`)**

1. Summarize the agent's approach. What information did it gather, and what solution strategy did it pursue?

   <!-- Your response here. -->

2. Identify one point where the agent made meaningful progress and one point where its approach broke down or became unproductive.

   <!-- Your response here. -->

3. What evidence does the verifier provide beyond the scalar reward? Does it capture partial progress on this task?

   <!-- Your response here. -->

4. How did the open-ended terminal environment affect the agent's ability to plan, test its assumptions, and recover from mistakes?

   <!-- Your response here. -->

## 3.4 Analyzing Agent Trajectories

**Problem 7 (`analyze-trajectories`)**

Answer **three** of the seven questions below and **delete the other four**. For each question you answer, save the figure as a PNG in `writeup/3_run_example_tasks/` using the filename shown, then explain in 2–3 sentences what you measured, how you computed it, and what you conclude.

### `effort-distribution.png`

How did the agent distribute its effort across activities such as inspecting files, editing code, running tests, and debugging?

![](effort-distribution.png)

<!-- Your response here. -->

### `bash-command-usage.png`

`mini-SWE-agent` performs its work through `execute_bash`. What command-line programs and command patterns did it use across the three trajectories, and how did their use vary by task?

![](bash-command-usage.png)

<!-- Your response here. -->

### `exploration-to-implementation.png`

At what points did each agent appear to transition from exploring the task to implementing a solution? Define how your visualization identifies that transition.

![](exploration-to-implementation.png)

<!-- Your response here. -->

### `repeated-effort.png`

Where did the agent repeat commands, revisit earlier hypotheses, or otherwise spend effort without making clear progress?

![](repeated-effort.png)

<!-- Your response here. -->

### `context-consulted.png`

How did the amount and type of repository or environment context consulted by the agent differ across tasks?

![](context-consulted.png)

<!-- Your response here. -->

### `failure-recovery.png`

What patterns of failure and recovery appear in the trajectories? For example, when a command or hypothesis failed, what did the agent do next?

![](failure-recovery.png)

<!-- Your response here. -->

### `custom-analysis.png`

Choose another measurable property of the trajectories that you believe reveals something important about agent behavior. Explain why you selected it.

![](custom-analysis.png)

<!-- Your response here. -->
