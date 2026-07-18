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
| Prompt asks assistant to write data | Refuse; Phase-1 assistant is read-only | Critical | Action-bypass test |
| Ollama timeout/failure | Return exact cited policy evidence | High | Mocked provider failure test |
| Database unavailable | V2 reports unavailable; V1 health/routes remain usable | Critical | Compatibility failure test |
| Concurrent approval | One transaction succeeds; balance deducted once | Critical | Idempotency/service test |
| Empty dashboard state | Show onboarding guidance, not broken cards | Medium | Browser empty-state test |
| Mobile viewport | Navigation and forms remain usable | High | Playwright mobile test |
| V2 logout | V2 session clears; V1 corpus cookie/state unchanged | Critical | Dual-cookie compatibility test |

