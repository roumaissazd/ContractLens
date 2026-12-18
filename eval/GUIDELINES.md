# Annotation guidelines

The gold files in `eval/gold/` follow these rules. Writing them down matters: a score only means
something if the reference is consistent.

1. **One item per sentence.** A sentence gets a single type, by priority
   `penalty > right > obligation > deadline`.
2. **penalty**: a sum or sanction owed when something goes wrong.
3. **right**: something a party *may* do (terminate, require, refuse...).
4. **obligation**: something a party *must* do. A time limit inside the sentence
   ("within 30 days", "no later than 2027-03-31") does not make it a deadline.
5. **deadline**: a date or term not attached to a party's action
   ("This agreement expires on 31 December 2029").
6. **Not annotated**: the purpose of the contract, definitions, list of parties, and administrative
   details (where notices are sent, contact details, bank account details).

## Change log

- 2026-12-18: rules written down. The first version of `service_agreement.json` labelled the
  delivery sentence as a *deadline* while labelling the payment sentence (also with a time limit)
  as an *obligation*. It now follows rule 4: both are obligations. v1 and v2 are both re-measured
  against the corrected gold, so the comparison stays fair.
