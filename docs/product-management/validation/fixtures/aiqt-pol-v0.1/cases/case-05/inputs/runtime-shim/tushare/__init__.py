class _Pro:
    def daily(self, **kwargs):
        raise TimeoutError("AIQT_FIXTURE_FORCED_TIMEOUT")


def pro_api(token=""):
    return _Pro()
