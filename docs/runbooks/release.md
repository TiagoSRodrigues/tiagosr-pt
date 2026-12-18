# Release

A release is a git tag on `main`. The deploy workflow reads the latest `vX.Y.Z` tag, puts it
in the `version` tag of every AWS resource and in the dashboard footer.

## v1.0.0 (launch)

1. Merge the stacked pull requests in order, each into the one below it or into `main`:
   Phase 2a, 2b, 2c, 3 (movies), 4 (restaurants), 5 (notes). CI must be green on each.
2. If the first deploy is not done yet, follow [first-deploy](first-deploy.md) up to
   step 5, including the optional Google, TMDB and Places steps you want.
3. Make yourself admin: `scripts/make-admin.sh <your e-mail>`.
4. Smoke test on app.tiagosr.pt, signed in as yourself:
   - [ ] Home shows Movies, Restaurants and Notes
   - [ ] Create a list in each app, add an entry, edit it, remove it
   - [ ] Share a list with a second account; it sees the list with the right role
   - [ ] Suggest an entry to that account; it accepts it into a list
   - [ ] Sign in as a guest (a new account, before any role change): the demo lists only,
         read-only
   - [ ] TMDB and Places search, if their keys are set; otherwise the "by hand" message
   - [ ] Light and dark theme, phone and desktop
   - [ ] `make api-status` says on; `make cost` shows only a few cents
5. Tag and push the tag. With `DEPLOY_ENABLED` set, push to `main` once more (or run the
   deploy workflow by hand) so the new tag reaches the resources and the footer:

   ```bash
   git checkout main && git pull
   git tag -a v1.0.0 -m "v1.0.0"
   git push origin v1.0.0
   ```

6. Check the dashboard footer shows `v1.0.0`.

## Later releases

- Patch (`v1.0.1`): fixes only. Minor (`v1.1.0`): new features. Major: breaking changes to
  data or the API (`/v2`).
- Add a section to [CHANGELOG.md](../../CHANGELOG.md) in the release's pull request, then
  tag after it merges.
