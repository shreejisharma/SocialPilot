from app.config import settings
from app.platforms.base import MetricsSnapshot, PlatformAdapter, PublishError, PublishResult, register


@register
class TwitterAdapter(PlatformAdapter):
    """Tweepy: v1.1 media upload (OAuth1) + v2 create_tweet. Requires an app with Read+Write permission."""
    name = "twitter"

    def is_configured(self) -> bool:
        return all([settings.twitter_api_key, settings.twitter_api_secret,
                    settings.twitter_access_token, settings.twitter_access_secret])

    def _clients(self):
        import tweepy
        auth = tweepy.OAuth1UserHandler(settings.twitter_api_key, settings.twitter_api_secret,
                                        settings.twitter_access_token, settings.twitter_access_secret)
        v1 = tweepy.API(auth)
        v2 = tweepy.Client(consumer_key=settings.twitter_api_key, consumer_secret=settings.twitter_api_secret,
                           access_token=settings.twitter_access_token,
                           access_token_secret=settings.twitter_access_secret)
        return tweepy, v1, v2

    def publish(self, text, image_path, image_url=None) -> PublishResult:
        tweepy, v1, v2 = self._clients()
        try:
            media_ids = [v1.media_upload(filename=str(image_path)).media_id_string] if image_path else None
            r = v2.create_tweet(text=text, media_ids=media_ids)
        except tweepy.TooManyRequests as exc:
            raise PublishError(f"Twitter rate limited: {exc}", retryable=True) from exc
        except tweepy.TwitterServerError as exc:
            raise PublishError(f"Twitter server error: {exc}", retryable=True) from exc
        except tweepy.TweepyException as exc:
            raise PublishError(f"Twitter error: {exc}") from exc
        tid = str(r.data["id"])
        return PublishResult(tid, f"https://x.com/i/web/status/{tid}")

    def fetch_metrics(self, external_id) -> MetricsSnapshot:
        _, _, v2 = self._clients()
        m = (v2.get_tweet(external_id, tweet_fields=["public_metrics"], user_auth=True).data or {}) \
            .get("public_metrics", {})
        return MetricsSnapshot(impressions=m.get("impression_count", 0), likes=m.get("like_count", 0),
                               comments=m.get("reply_count", 0),
                               shares=m.get("retweet_count", 0) + m.get("quote_count", 0))
