# Final history export after the old answer

The package includes full available history up to its saved cutoffs. The source root chat remains active while this answer is being prepared. Its final answer and some completed command/child results therefore require one final capture. **Do not call this source-history boundary complete before that step.**

After the old chat's final answer is visible and all package preparation has stopped, run:

```sh
python3 $HOME/Code/OMA-VERSTAS-HANDOFF-20261126/tools/finalize_history.py
```

The Owner can run this in Terminal, or authorize the standalone acceptance chat to run it before acceptance. It uses the installed CLI's documented App Server **read-only** history methods; it does not resume/start a model turn, generate images, publish, deploy, change authentication, or delete anything. Running it too early refuses closure if the old latest turn is still in progress.

It captures complete final turns where necessary (so an earlier running command's updated result is not lost), newer child turns, and append-only native log tails. Final-pass records supersede earlier rows with the same thread/item ID. Native tail capture verifies the preserved prefix before recording appended bytes. It writes a timestamped receipt and `manifest/final-history-export.json`.

Require **PASS**, validate the new files' checksums, then continue independent new-chat acceptance. If it reports an active source, changed prefix, missing anchor or unavailable history, preserve the old session and investigate the specific item. The script does not grant approval to delete the old chat.

The support was verified using installed CLI `0.171.0-alpha.13`, desktop `26.1117.41037`/build29803. Source documentation: [Codex App Server — read history](https://learn.chatgpt.com/docs/app-server#read-a-stored-thread-without-resuming). The default daemon proxy socket was unavailable, so the exporter uses a short-lived stdio read client. No shared SQLite file is copied or edited.
