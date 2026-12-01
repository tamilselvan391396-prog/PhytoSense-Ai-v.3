# PhytoSense AI Android WebView wrapper

This folder is an Android Studio project that wraps the existing PhytoSense web app in a native Android shell. It supports the website's photo picker/camera capture flow and optional browser geolocation permissions. It does not contain or expose the DeepSeek API key.

## Before building

1. Deploy the PhytoSense FastAPI website first (for example, to Vercel) and set `DEEPSEEK_API_KEY` in the hosting provider's server-side environment variables.
2. Confirm the deployed website works in a normal mobile browser and `/health` reports `api_key_configured: true`.
3. Open this `android` folder in Android Studio.
4. Set the deployed HTTPS URL as a Gradle project property named `PHYTO_WEB_URL`, e.g. in `android/gradle.properties` add:
   `PHYTO_WEB_URL=https://your-real-project.vercel.app/`
   Do not include a trailing path other than `/`.
5. Sync Gradle, then choose **Build > Build Bundle(s) / APK(s) > Build APK(s)**.
6. Android Studio will create the debug APK under `android/app/build/outputs/apk/debug/`.

For a release APK, use **Build > Generate Signed Bundle / APK** and create/store your signing key securely.

## Requirements

- Android Studio with Android SDK Platform 35 and JDK 17.
- Internet access on the phone.
- A deployed HTTPS PhytoSense website/API. The wrapper is not a standalone offline copy of the Python backend.

## Permissions

- Internet: required to load the hosted app and call the API.
- Camera/photo picker: used by the web app's photo upload controls.
- Location: optional, requested only when the user taps the location feature.

## Troubleshooting

- Blank screen: check `PHYTO_WEB_URL`, HTTPS certificate, and that the website opens in Chrome.
- API not configured: add `DEEPSEEK_API_KEY` to the hosting provider and redeploy.
- Photo picker not opening: update Android System WebView / Chrome and rebuild.
