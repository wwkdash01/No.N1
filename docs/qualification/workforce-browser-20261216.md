# Workforce identity and browser qualification, 2026-12-16

The integration used No.N1 100b4cf, DiOS 6e31613, DiAgent a672d22 and the identity module from Panelion 5a11e16. See [resource qualification](workforce-introspection.md) for the standalone SDK and SCIM checks.

Use a disposable organization and independent browser profiles. Register the exact Web callback and Workforce resource URI. Map the operator by the configured issuer and subject. Register the gateway once and provision separate credentials for backend introspection and trusted page follow. Never infer an operator role from a public client identifier.

| Exercise | Observed |
|---|---|
| Enter the business site, follow the Workforce login route, then open the platform console | One interactive login. Workforce session authenticated, console listed an authorized target |
| Complete a second operator's connection with the first account | Callback rejected with 403. The second account remained disconnected |
| Grant with the correct account and disconnect | The connection changed from active to inactive |
| Deny a new consent while an earlier grant is active | The earlier grant remained usable. Repeating the callback returned 400 |
| Wait for the five-minute token lifetime and request both resources again | Both connections survived rotation. The subsequent real model turn completed all three tools |
| Create, assign, change the test employee and dispatch | The follow page acknowledged the operation. The candidate used a freshly trialled employee in its own execution scope. One attempt succeeded and produced two artifacts |
| Compare the work round to the matching execution page | Both showed the same run. The human review controls were available and no decision was submitted |
| Stop the former identity provider | A new login succeeded. Existing employee and work counts were unchanged at cutover |

The first consent form omitted its decision. The identity provider and the gateway fixed the submit and denial paths. A multi-scope refresh initially failed before the gateway omitted the optional scope on refresh. The failed turn only listed tools. The operator checked the unchanged work version and absence of a run before reassigning. No unknown write was replayed.

[Browser observations](../evidence/workforce-browser-20261216/browser.txt) and [normalized outcomes](../evidence/workforce-browser-20261216/results.json) omit credentials, account data and live identifiers. Verify sha256.txt in the evidence directory. This checks the review boundary. It does not certify human acceptance, enterprise directory integration or recovery of an entire host.

For rollback, stop new writes and inspect in-flight receipts. Restore the prior issuer, application configuration, gateway and routes together. Start new browser sessions and reconnect resources. Keep work history, operator bindings and decisions intact. Do not rewrite employee execution identities to fit another environment.
