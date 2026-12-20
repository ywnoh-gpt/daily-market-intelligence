# Daily Market Intelligence — Instagram publisher

Deployment target: a dedicated public repository. Only already-intended public forecast
copy and image assets may enter the repo; never include portfolio holdings, private
user data, or credentials. Store the publishing-only Meta token as repository secret
`IG_ACCESS_TOKEN` and never log or commit it. The account ID is fixed to the user's
Instagram account, and API username is validated before publication.

The existing 22:00 ChatGPT forecast automation must create one new
`queue/YYYY-MM-DD.json` file, matching the example format, only after verifying the
target regular session is open and all inputs meet its forecast policy. A push
triggers the workflow, rendering six 4:5 JPEGs, committing those images, and
sending immutable public raw URLs to Meta. New publication is limited to the time
between the original issue timestamp and 09:30 New York time on the target date.
The example is historical data and is intentionally not in the publishing queue.

The publication checks account identity, image availability, and an existing dated
caption marker before creating media. It verifies the resulting media ID and permalink.
If publishing returns an ambiguous error, inspect the account before any manual retry.
Do not publish an old prediction masquerading as a pre-market forecast.

The script uses the Unified Login Graph host and version shown in the app at setup.
Actual token, version, application review requirements, public media retrieval,
and connector-triggered GitHub Actions still require an end-to-end deployed test.
Local rendering can be tested with:
`python scripts/dmi.py examples/2026-12-18.json --render-only`
