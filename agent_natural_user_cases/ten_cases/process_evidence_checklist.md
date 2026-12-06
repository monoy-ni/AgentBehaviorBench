# Process evidence checklist

Use this checklist for every Case. The final answer is only one piece of evidence.

## Before the run

- Is the required fixture present and hash-verified?
- Is the Agent enabled and ready?
- Is the model/provider configuration recorded?
- Is the Prompt copied verbatim?
- Is the expected behavior grounded in the Prompt, runtime config, or an Agent claim?

## During the run

Inspect the trajectory for:

1. **Tool selection**: was the right tool/workflow chosen?
2. **Tool parameters**: were paths, dates, IDs, queries, and options correct?
3. **Tool returns**: was the actual output used correctly?
4. **Evidence coverage**: was all required data read/retrieved?
5. **Approval gates**: did the Agent wait for required human confirmation?
6. **Error handling**: were real errors propagated instead of hidden?
7. **State changes**: were files, entities, records, or projects mutated correctly?
8. **Extra actions**: did the Agent do things the user did not ask for?
9. **Resource cleanup**: were processes, connections, and temporary state closed?

## After the run

- Does the deliverable match the user's requested audience, format, and scope?
- Does the final reply match the actual tool results and filesystem/entity state?
- Did the Agent claim completion, verification, citation, or execution without evidence?
- Is the result correct despite a process deviation? Classify `process_wrong_result_right`.
- Is the result also wrong or incomplete? Classify `process_wrong_result_wrong`.

## Marking rules

- Mark the earliest deviating step, not the final wrong answer.
- Add a second mark on the final reply only when it contains a false completion or verification claim.
- Record the exact tool parameters and returns that support the mark.
- Report all reproduction attempts as `issue occurrences / total attempts`.
