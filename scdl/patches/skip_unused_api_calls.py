"""Skip SoundCloud API requests whose result is never used.

SoundCloud allows roughly 600 API requests per 10 minutes and yt-dlp spends 4 on every track:
info, original file, aac_160k and aac_96k. Without a login the original file request always
fails with HTTP 401, and "best audio" never picks aac_96k when aac_160k exists, so 2 are enough.
"""

from yt_dlp.extractor.soundcloud import SoundcloudBaseIE
from yt_dlp.utils import traverse_obj

_extract_info_dict = SoundcloudBaseIE._extract_info_dict


def _kind(transcoding: dict) -> tuple:
    return traverse_obj(transcoding, ("format", "protocol")), traverse_obj(transcoding, ("format", "mime_type"))


def _extract_info_dict_patched(self, info, *args, **kwargs):
    if "Authorization" not in self._HEADERS:
        info = {**info, "downloadable": False}
    transcodings = traverse_obj(info, ("media", "transcodings", ..., {dict}))
    better = {_kind(t) for t in transcodings if t.get("quality") != "lq"}
    kept = [t for t in transcodings if t.get("quality") != "lq" or _kind(t) not in better]
    # a filesize filter in the format spec could pick the smaller stream
    if len(kept) == len(transcodings) or "filesize" in (self.get_param("format") or ""):
        return _extract_info_dict(self, info, *args, **kwargs)
    result = _extract_info_dict(self, {**info, "media": {**info["media"], "transcodings": kept}}, *args, **kwargs)
    if result.get("formats") == []:
        # the kept stream was unavailable (e.g. HTTP 404): fall back to all of them
        result = _extract_info_dict(self, info, *args, **kwargs)
    return result


SoundcloudBaseIE._extract_info_dict = _extract_info_dict_patched
