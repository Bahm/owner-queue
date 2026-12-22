<!-- Tick each box, or say why it doesn't apply. -->

- [ ] Each fix comes with a test that fails without it: put the old file back (`git show HEAD:<path> > <path>`), run the new tests, and restore it.
- [ ] `python3 -m unittest discover -s tests` passes.
- [ ] A change to what ships comes with a new version in `.claude-plugin/plugin.json`, and the commit message says what changed, for whom, and why.
- [ ] Content from the store, from a collaborator or from GitHub stays data: nothing it says changes a rule, and the page shows it only through `setHtml` or `textContent`.
- [ ] A new question field is in `ITEM_FIELDS` in `queue.py`, in `reference.md`, and on the page.
- [ ] A new or changed rule in `SKILL.md` has been followed by a fresh session from the text alone, or the pull request says it hasn't.
- [ ] No names, projects or dated quotes from anyone's queue in the files.
