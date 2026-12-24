# Foundation tooling continuation

Inherited template tooling is ready for a local foundation check. The new repository's owner, CI results, ruleset and Project settings need their own evidence.

- Run sh scripts/check.sh on the current source. Confirm the required check and branch rules on GitHub if configured.
- Record the reviewer, source SHA, check links and any pending setup in this file. Set the service owner and status in the catalog after verification.
- Change tooling through an issue-linked PR. If service registration stops midway, inspect the working tree and active processes before recovering a stale catalog lock.

The v1.20.0 candidate adds the repository skill PR gate, Project sprint intake and Pipeline verification, plus the Android PR workflow example. Check the exact candidate with Foundation and exercise negative cases before applying the examples to downstream apps.

## Service ownership check for #112

On base ca35d3a, the candidate compares base and head service ownership and rejects whitespace-only edits. Local Python 3.12 ran all 66 foundation cases with strict encoding, including source moves, unrelated edits, removed continuations and newly registered source paths. Verify both supported runners on the exact PR before adoption. The bundled skill versions stay unchanged.
