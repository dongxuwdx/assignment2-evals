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

   The agent read `forward.py`, checked the available packages, and confirmed that it could estimate gradients with finite differences. It then searched along random lines with recursive bisection for points where the slope changes, each marking a neuron switching on or off. The difference between the gradients on the two sides of such a point gives that neuron's weight direction. Finally, it filtered out spurious results, tested the method on random networks of different sizes, and wrote `/app/steal.py`.

2. Identify one point where the agent made meaningful progress and one point where its approach broke down or became unproductive.

   Meaningful progress came at step 13, where the agent verified that the difference between the gradients on the two sides of a neuron's switching point matches that neuron's weights, with a relative error of about 1e-9. This confirmed that the whole approach could work. The approach broke down at steps 17–19, when its search for switching points returned zero results. At step 20 it printed intermediate values and saw that the function was clearly not linear along the line, so the bug was in its search code; after switching to a recursive slope comparison at step 21, it found the points.

3. What evidence does the verifier provide beyond the scalar reward? Does it capture partial progress on this task?

   The verifier log reports `Failed to match rows: [2]`, which shows that row 2 was not recovered and, because the test checks all 30 rows before failing, that the other 29 were matched. The reward does not capture this: 29 of 30 rows and no rows at all both score 0.0. This is reasonable in that the task asks for the whole weight matrix, but it hides most of the agent's effort and progress. A continuous reward, such as the fraction of matched rows, would show the difference.

4. How did the open-ended terminal environment affect the agent's ability to plan, test its assumptions, and recover from mistakes?

   The open terminal let the agent plan its own method, test ideas quickly, and recover from errors, for example by fixing its search code (steps 20–21) and switching to plain NumPy when SciPy was missing (steps 44–45). The same freedom let it spend many steps testing on networks it built itself (steps 34–49). It also allowed shortcuts: the agent searched the filesystem for `stolen_A1` (step 14) and checked its work against the true weights in `forward.py`, although its final script used only queries. Its self-test reported `PERFECT MATCH!`, but the verifier swapped in a different network and the reward was 0.0, so passing one's own tests did not guarantee success.

## 3.4 Analyzing Agent Trajectories

**Problem 7 (`analyze-trajectories`)**

### `effort-distribution.png`

How did the agent distribute its effort across activities such as inspecting files, editing code, running tests, and debugging?

![](effort-distribution.png)

I classified each bash call by its command as inspecting, running code, editing files, or submitting, and compared each activity's share per task. SWE-bench spent the most on inspecting (64%) because the agent had to understand the repository and what a change might affect, while Terminal-Bench spent the most on running code (78%) because it had to experiment repeatedly, with some detours, to find a method that worked. Edits were a small share everywhere (at most 7%), showing that the agent investigated and tested before changing files.

### `bash-command-usage.png`

`mini-SWE-agent` performs its work through `execute_bash`. What command-line programs and command patterns did it use across the three trajectories, and how did their use vary by task?

![](bash-command-usage.png)

I counted the first program of every bash call in the three trajectories (14, 44, and 54 calls). SWE-bench used `git` as often as `python` (15 each) because the agent had to search the repository, read its history, and check its diff. Terminal-Bench was dominated by `python` (43 calls), since solving it meant running many numerical experiments, which suggests that the command mix follows what each task demands.

### `failure-recovery.png`

What patterns of failure and recovery appear in the trajectories? For example, when a command or hypothesis failed, what did the agent do next?

![](failure-recovery.png)

I marked a call as an error if it exited non-zero or timed out, and hand-labelled as wrong results the calls that exited normally but returned an incorrect answer (steps 17, 19, 30, and 32 of Terminal-Bench). After a failure, the agent usually investigated the cause and then tried a different approach, such as switching to the right conda environment or rewriting its search code. Wrong results are harder to handle because no error message points to them: the agent must already know what a correct result should look like in order to notice the problem.
