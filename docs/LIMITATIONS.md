# Limitations

## Session Dependence

Probe results are specific to the browser session, account state, route, and runtime environment used for that run.

## JS Shells Are Not Proof Of Absence

A login wall or JS shell only proves that the probe could not validate applicant data through that surface. It does not prove the data does not exist elsewhere in the product.

## CDP Attachment Requirement

The automated probe requires Chrome or Edge to expose a remote debugging endpoint. If the browser was not started with a remote debugging port, the probe can only report an attach failure.

## Metadata-Only Design

The probe intentionally prefers:

- page titles
- final URLs
- section/entity visibility
- counts-only observations
- redacted request summaries

It intentionally avoids persisting:

- applicant names
- emails
- phone numbers
- cover-letter text
- resume text
- cookies
- tokens
- raw HTML

## Route Coverage

The current automation focuses on a narrow target route and general page-state heuristics. It does not attempt deep route discovery or broad dashboard crawling.
