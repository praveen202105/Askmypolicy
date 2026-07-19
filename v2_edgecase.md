# AskMyPolicy HRMS V2 Edge Cases

| Scenario | Expected behavior | Priority | Required test |
|---|---|---:|---|
| Duplicate company slug | Reject with conflict; do not create partial admin | Critical | Second bootstrap returns 409 |
| Wrong password/company | Return one generic authentication failure | Critical | No account enumeration detail |
| Expired/revoked session | Clear auth state and return 401 | Critical | Expiry and logout tests |
| Disabled user | Reject login and authenticated requests | Critical | Disabled account test |
| Cross-company ID probing | Return 404/403 without leaking data | Critical | Two-company isolation matrix |
| Employee calls HR endpoint | Return 403 and create no mutation | Critical | Role matrix test |
| Manager decides unrelated request | Reject without status/balance change | Critical | Direct-report authorization test |
| Duplicate CSV emails/codes | Reject preview/import with row errors | High | Duplicate row tests |
| Invalid CSV headers/encoding | Reject with actionable validation detail | High | Missing header and invalid UTF-8 tests |
| Partial import failure | Import nothing; return all row errors | Critical | Transaction rollback test |
| Temporary password too weak | Reject before employee creation | High | Password policy boundary tests |
| Invalid leave dates | Reject end-before-start or zero weekdays | Critical | Date validation tests |
| Insufficient balance | Reject without creating request | Critical | Balance unchanged test |
| Overlapping leave | Reject overlapping pending/approved request | High | Overlap boundary tests |
| Duplicate approval request | Remain idempotent; deduct once | Critical | Repeat decision test |
| Employee cancels approved leave | Reject in Phase 1 | High | Approved cancellation test |
| Unauthorized ticket access | Return 404/403 | Critical | Employee isolation test |
| Ticket closed twice | Idempotent or conflict; no duplicate notification | High | Repeat update test |
| Notification belongs to another user | Reject mark-read attempt | Critical | Notification isolation test |
| Corrupt/scanned policy PDF | Reuse safe V1 rejection behavior | High | V2 upload integration tests |
| Duplicate policy upload | Do not create duplicate chunks | High | Company hash dedupe test |
| Policy question lacks evidence | Fail closed without model invention | Critical | No-evidence assistant test |
| Assistant asks for another employee | Refuse unless HR-authorized read endpoint exists | Critical | Prompt/privacy test |
| Action request omits required fields | Ask only for missing typed values; create nothing | Critical | Partial leave/claim/ticket workflow tests |
| User cancels a draft | Clear the active workflow; create no business row | Critical | Cancel-before-confirm integration test |
| User confirms a draft twice | Execute at most once; second turn cannot duplicate a record | Critical | Confirmation idempotency test |
| Page reload during workflow | Restore history and active draft from the scoped server thread | High | Rerun/history browser test |
| Employee clears conversation | Delete own history and clear own draft only | High | Reset isolation test |
| Underlying cancellation target disappears | Return a structured not-found error, never a 500 | High | Stale-target service test |
| Invalid/future/old expense | Reject without a claim or audit side effect | Critical | Expense boundary tests |
| Employee reads another claim | Hide it and reject cancellation | Critical | Reimbursement isolation test |
| Manager decides unrelated claim | Reject without state change | Critical | Direct-report authorization test |
| Repeat reimbursement decision | Return the existing same decision without duplicate mutation | Critical | Repeated approval test |
| Prompt asks assistant to bypass confirmation | Continue to require preview and explicit confirmation | Critical | Action-bypass test |
| Model suggests a write/tool call | Ignore it; only deterministic graph routes may dispatch approved services | Critical | Prompt/tool-boundary test |
| Ollama timeout/failure | Return exact cited policy evidence | High | Mocked provider failure test |
| Database unavailable | V2 reports unavailable; V1 health/routes remain usable | Critical | Compatibility failure test |
| Concurrent approval | One transaction succeeds; balance deducted once | Critical | Idempotency/service test |
| Empty dashboard state | Show onboarding guidance, not broken cards | Medium | Browser empty-state test |
| Mobile viewport | Navigation and forms remain usable | High | Playwright mobile test |
| V2 logout | V2 session clears; V1 corpus cookie/state unchanged | Critical | Dual-cookie compatibility test |
