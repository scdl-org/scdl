from logging import Logger, LoggerAdapter

import yt_dlp
import yt_dlp.options

"""Copied from
https://github.com/yt-dlp/yt-dlp/blob/0b6b7742c2e7f2a1fcb0b54ef3dd484bab404b3f/devscripts/cli_to_api.py
"""
_create_parser = yt_dlp.options.create_parser


def _parse_patched_options(opts):
    patched_parser = _create_parser()
    patched_parser.defaults.update(
        {
            "ignoreerrors": False,
            "retries": 0,
            "fragment_retries": 0,
            "extract_flat": False,
            "concat_playlist": "never",
        }
    )
    yt_dlp.options.create_parser = lambda: patched_parser
    try:
        return yt_dlp.parse_options(opts)
    finally:
        yt_dlp.options.create_parser = _create_parser


_default_opts = _parse_patched_options([]).ydl_opts


def cli_to_api(opts):
    opts = yt_dlp.parse_options(opts).ydl_opts

    diff = {k: v for k, v in opts.items() if _default_opts[k] != v}
    if "postprocessors" in diff:
        diff["postprocessors"] = [pp for pp in diff["postprocessors"] if pp not in _default_opts["postprocessors"]]
    return diff


class YTLogger(Logger):
    def debug(self, msg: object, *args, **kwargs):
        # For compatibility with youtube-dl, both debug and info are passed into debug
        # You can distinguish them by the prefix '[debug] '
        if isinstance(msg, str) and msg.startswith("[debug] "):
            super().debug(msg, *args, **kwargs)
        else:
            self.info(msg, *args, **kwargs)


class CredentialRedactingLogger(LoggerAdapter):
    def __init__(self, logger, credentials):
        super().__init__(logger, {})
        # Include repr-escaped values, as yt-dlp logs a repr of its parameter dict.
        self._credentials = sorted(
            {form for value in credentials if isinstance(value, str) and value for form in (value, repr(value)[1:-1])},
            key=len,
            reverse=True,
        )

    def debug(self, msg, *args, **kwargs):
        # YTLogger routes yt-dlp progress/info messages via debug(), even when
        # the underlying logger is not enabled for DEBUG.
        msg, kwargs = self.process(msg, kwargs)
        self.logger.debug(msg, *args, **kwargs)

    def process(self, msg, kwargs):
        if isinstance(msg, str):
            for credential in self._credentials:
                msg = msg.replace(credential, "PRIVATE")
        return msg, kwargs
