# Facebook and Instagram

Every new article is posted automatically to the UltiMag Facebook page and Instagram account, a few
minutes after it goes live on the site. The post uses the article's social card (a 4:5 image made by
`tools/new_article.py`), its title and excerpt, and the link (on Instagram: "lien dans la bio").
It is free: it uses Meta's own publishing API from GitHub Actions (`.github/workflows/social.yml`,
`tools/social_post.py`). Nothing is posted until the setup below is done.

## One-time setup (about 15 minutes)

### 1. Instagram: switch to a professional account and link it to the page

1. In the Instagram app, on the UltiMag account: **Settings → Account type and tools → Switch to
   professional account**, and choose Creator or Business (both are free).
2. On Facebook, open the UltiMag page as its admin: **Settings → Linked accounts → Instagram →
   Connect**, and log in to the UltiMag Instagram account.
3. In the Instagram profile, put `https://ultimag.franexsolutions.com` as the website (this is the
   "lien dans la bio" the posts point to).

### 2. Create a Meta app (free, private to you)

1. Go to [developers.facebook.com](https://developers.facebook.com), log in with the Facebook account
   that manages the UltiMag page, and accept the developer terms if asked.
2. **My Apps → Create app.** Name it "UltiMag posting". When asked what the app does, choose the
   option to **manage a Page / Instagram content** (or "Other", then app type **Business**).
3. In the app's **App settings → Basic**, note the **App ID**, and click **Show** next to the
   **App secret**. Keep this page open; you will paste both in step 4.

The app can stay in development mode: it only posts to pages you manage, so it needs no review.

### 3. Get a token with the right permissions

1. Open the [Graph API Explorer](https://developers.facebook.com/tools/explorer/).
2. On the right, choose your app under **Meta App**, and **User Token** under **User or Page**.
3. Under **Permissions**, add: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`,
   `instagram_basic`, `instagram_content_publish` (and `business_management` if it is offered).
4. Click **Generate Access Token**. In the Facebook window, choose the **UltiMag page** and the
   **UltiMag Instagram account**, and allow everything.
5. Copy the token (the long text in the **Access Token** field). It is valid for about an hour,
   which is plenty for step 4.

### 4. Save the keys on GitHub

In a terminal, from this folder (`gh` must be logged in to GitHub: `gh auth login`):

```bash
python3 tools/meta_setup.py
```

Paste the App ID, the App secret and the token when asked (secrets are typed hidden), and pick the
UltiMag page. The script turns the token into a page token that does not expire and saves
`META_PAGE_TOKEN`, `FB_PAGE_ID` and `IG_USER_ID` as secrets of the repository. Nothing is printed
or written to disk.

From then on, posting is automatic. To post a particular article by hand, or to see what would be
posted: GitHub → **Actions → Post to Facebook and Instagram → Run workflow**.

## If something goes wrong

- The run log of **Post to Facebook and Instagram** shows Meta's error message for each article.
  An article that fails three times is left aside; `tools/social-posted.json` lists what was posted.
- If you change the Facebook password or remove the app's access, the page token stops working:
  run steps 3 and 4 again.
