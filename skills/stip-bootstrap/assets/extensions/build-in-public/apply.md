# build-in-public — apply

## Method

The walking skeleton here is the habit, not the launch: one small update carried end to end (harvest, proof, redaction, draft, owner review, log) before anything bigger. Each later update is a thin slice through the same path.

1. **Harvest from the work.** Read the diff, the changelog entry, the contract and the check report. List what shipped, what was learned, which decision was made and what it cost, and any numbers the owner allows.
2. **Pick one story per post.** A demo, a lesson, a decision or a failure. Include the downs as well as the wins, because a feed of wins only reads as bragging.
3. **Make the proof before the words.** Capture from the deployed or release build with a demo account and fake data. Crop to the point, add captions so a video works without sound, and note the version shown.
4. **Redact every asset.** Check text, snippets, screenshots at full size, each scene of a recording, and file metadata. Look for tokens and environment variables, `.env` contents, emails and names, internal hostnames, file paths that reveal usernames, private repository remotes, other browser tabs and desktop notifications. Run a secret scanner on text where one exists; images and video need eyes. Record what was checked and how.
5. **Draft for the channel**, using storytelling for structure and claims.
   - **X post or thread.** The first post stands alone: the result, the native media, one idea. Later posts carry how it works, the link and the ask. Count characters the way X does: most characters count as one, emoji as two, every link as 23, attached media as zero. Many makers put the link in the first reply so the opening post carries the media; recommend that and let the owner decide.
   - **Changelog.** A dated entry on the agreed rhythm. Its "you can now…" story comes from `storytelling`, and the formal record of versions from `release-management`.
   - **Show HN.** Only when strangers can try it now, ideally without signing up. The title says what it is; the first comment explains what you built and why.
   - **Longer write-up or devlog.** When the lesson is reusable beyond this product.
6. **Check every claim** against what users can access today. Label previews as previews, and present roadmap items as intentions without dates.
7. **Hand over a review packet.** Final text per channel with character counts, the assets, the claim-to-evidence list, the redaction notes, suggested timing, and short answers to the two or three questions readers are likely to ask, including the sceptic's. The owner approves, edits, cuts or posts.
8. **After the owner posts,** log what was said, where and when; route feedback to issues for triage; publish corrections in the same place as the original claim.

A launch post is a production event, because strangers arrive at once. Before proposing one, confirm with the relevant domains that the product works for a newcomer, errors are reported, a spike is affordable, and a support channel exists.

## Pitfalls, stated as practice

- When the draft describes something users cannot use yet, label it as in progress or cut it, because vaporware spends the trust you need at launch.
- When a screenshot or recording is needed, capture it from a demo account with fake data and crop tightly, because a leaked key or customer email cannot be recalled.
- When the owner hesitates about a number or detail, leave it out and note the boundary, because transparency is a tool and the owner's comfort sets its limits.
- When a fixed vulnerability would make a good story, wait until the fix is released and users have had time to update, and coordinate with `security-engineering`, because details of an open hole help attackers first.
- When a public request gets loud, log it as input for `product-strategy`, because the loudest followers are not necessarily the customers.
- When a week is quiet, share a small change or one lesson, because a steady record compounds and silence breaks momentum.
- When a community has rules, such as Show HN's, follow them exactly, because one broken rule costs more credibility than the post earns.
- When a reply points out a mistake, thank them and correct it publicly, because accepting correction is part of learning in public and builds more trust than being right.
