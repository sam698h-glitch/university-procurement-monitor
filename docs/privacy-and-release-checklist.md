# Privacy and release checklist

Use this checklist before publishing a repository, release, example, screenshot,
or issue attachment.

## Data

- [ ] Examples use fictional institutions, people, companies, amounts, and URLs.
- [ ] No customer data, private research data, internal lists, or raw source
      datasets are included.
- [ ] No personal email addresses, account names, local filesystem paths, or
      cloud-drive paths are included.
- [ ] No passwords, API keys, tokens, cookies, or session data are included.
- [ ] State files and generated outputs are excluded.

## Repository history

- [ ] The public repository starts from a clean first commit.
- [ ] Local drafts, deleted files, and private commit history are not pushed.
- [ ] Commit author name and email are the identities the maintainer intends to
      publish.
- [ ] The selected licence and copyright holder are present in `LICENSE`.

## Verification

- [ ] Search every file for email addresses, absolute local paths, credential
      keywords, and real organisation names that should not be published.
- [ ] Run the full test suite from a clean checkout.
- [ ] Run the offline demo and inspect its output.
- [ ] Read the complete file list and diff once more before pushing.
