---
name: resolve-policy-version
description: Resolve one or two valid dates using an independent knowledge cutoff.
metadata:
  version: "1.0"
---
Given dated claims and retrieved versions, exclude later knowledge. At each date
use the highest authority effective version and follow its explicit replacement
links. Never treat a forward as an update. Cite one exact document per date.
For example, a March replacement leaves February with the original approver.
See the temporal family, especially the retroactive correction cases.
