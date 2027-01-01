# -*- coding: utf-8 -*-
"""Light abuse protection for an open bot: a daily cap and a length cap.

Nothing here identifies a student beyond their Telegram id and a counter, which is
what a daily cap needs and nothing more.
"""
from . import messages_ar


class Limiter:
    def __init__(self, store, config):
        self.store = store
        self.config = config

    def check(self, user_id):
        """None when the student may go ahead, otherwise the message to send."""
        used = self.store.usage_today(user_id)
        if used["jobs"] >= self.config.daily_jobs:
            return messages_ar.DAILY_CAP.format(n=self.config.daily_jobs)
        if self.config.daily_minutes and used["seconds"] >= self.config.daily_minutes * 60:
            return messages_ar.DAILY_MINUTES_CAP.format(n=self.config.daily_minutes)
        return None

    def too_long(self, seconds):
        limit = self.config.max_minutes * 60
        return seconds is not None and seconds > limit

    def record(self, user_id, seconds):
        self.store.add_usage(user_id, seconds or 0)

    def remaining(self, user_id):
        used = self.store.usage_today(user_id)
        return max(0, self.config.daily_jobs - used["jobs"])
