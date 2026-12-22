# Facebook and Instagram

Every new article is posted automatically to the UltiMag Facebook page and Instagram account, a few
minutes after it goes live on the site. The post uses the article's social card (a 4:5 image made by
`tools/new_article.py`), its title and excerpt, and the link (on Instagram: "lien dans la bio" and the section of the menu to open). The photo is credited.
It is free: it uses Meta's own publishing API from GitHub Actions (`.github/workflows/social.yml`,
`tools/social_post.py`). Nothing is posted until the setup below is done.

## One-time setup (about 20 minutes)

### 1. Instagram: switch to a professional account and link it to the page

1. In the Instagram app, on the UltiMag account: **Settings → Account type and tools → Switch to
   professional account**, and choose Creator or Business (both are free).
2. On Facebook, open the UltiMag page as its admin: **Settings → Linked accounts → Instagram →
   Connect**, and log in to the UltiMag Instagram account.
3. In the Instagram profile, put `https://ultimag.franexsolutions.com/?s=ig` as the website. This is
   the "lien dans la bio" the posts point to; `?s=ig` shows these readers as Instagram on the dashboard.

### 2. Create a Meta app (free)

1. Go to [developers.facebook.com/apps](https://developers.facebook.com/apps), log in with the Facebook
   account that manages the UltiMag page, and accept the developer terms if asked.
2. **Create app.** Name: `UltiMag posting`, and your contact email.
3. Use cases: tick **Manage everything on your Page** and **Manage messaging & content on Instagram**.
4. Business portfolio: **I don't want to connect a business portfolio yet**. Then create the app.
5. In the dashboard, open **Manage everything on your Page → Customize** and add `pages_manage_posts`
   and `pages_read_engagement`.
6. Open **Manage messaging & content on Instagram → Customize → API setup with Facebook Login** (not
   "Instagram Login") and click **Add all required permissions** for content.

### 3. Publish the app

Do not skip this: while an app is in development mode, only its own team sees what it posts.

1. **App settings → Basic**, fill in and save:
   - Privacy policy URL: `https://ultimag.franexsolutions.com/confidentialite`
   - User data deletion → Data deletion instructions URL:
     `https://ultimag.franexsolutions.com/confidentialite#suppression`
   - Category: News (or the closest one)
   - App icon: the file `tools/meta-app-icon.png` of this folder
2. **Publish** in the left menu, then **Publish** at the bottom right. It needs no App Review: the app
   only posts to a page and an account that you manage yourself.
3. Back in **App settings → Basic**, note the **App ID**, and click **Show** next to **App secret**.
   Keep this page open for step 5.

### 4. Get a token with the right permissions

1. Open the [Graph API Explorer](https://developers.facebook.com/tools/explorer/).
2. On the right, choose your app under **Meta App**, and **User Token** under **User or Page**.
3. Under **Permissions**, add: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`,
   `instagram_basic`, `instagram_content_publish` and `business_management`.
4. Click **Generate Access Token**. In the Facebook window, choose the **UltiMag page** and the
   **UltiMag Instagram account**, and allow everything.
5. Copy the token (the long text in the **Access Token** field). It is valid for about an hour,
   which is plenty for step 5.

### 5. Save the keys on GitHub

In a terminal, from this folder (`gh` must be logged in to GitHub: `gh auth login`):

```bash
python3 tools/meta_setup.py
```

Paste the App ID, the App secret and the token when asked (secrets are typed hidden), and pick the
UltiMag page. The script turns the token into a page token that does not expire and saves
`META_PAGE_TOKEN`, `FB_PAGE_ID` and `IG_USER_ID` as secrets of the repository. Nothing is printed
or written to disk.

From then on, posting is automatic: after each new article, up to three posts go out, the newest
articles first. Articles more than two days old are skipped, unless they
are listed in `tools/social-queue.json`: `--queue` posts the next one of that list (its schedule is in
`.github/workflows/social.yml`). To post a particular article by hand, or to see what would be
posted: GitHub → **Actions → Post to Facebook and Instagram → Run workflow**.

## If something goes wrong

- You see the posts but your friends do not: the Meta app is not published (step 3).
- The run log of **Post to Facebook and Instagram** shows Meta's error message for each article.
  An article that fails three times is left aside; `tools/social-posted.json` lists what was posted.
- If you change the Facebook password or remove the app's access, the page token stops working:
  run steps 4 and 5 again.
