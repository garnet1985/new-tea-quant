"""Utils 门面 — date / types / io / math / markdown / locale / pkg / net / process / source。"""

from __future__ import annotations

from typing import Any

from core.infra.utils.core.date.date_utils import DateUtils
from core.infra.utils.core.io.csv_io import CsvIo
from core.infra.utils.core.io.file_io import FileIo
from core.infra.utils.core.locale.locale_utils import LocaleUtils
from core.infra.utils.core.net.ssl_context import https_context, urlopen_https
from core.infra.utils.core.pkg_index import PkgIndex
from core.infra.utils.core.markdown import MarkdownMgr
from core.infra.utils.core.math.deterministic_random import DeterministicRandom
from core.infra.utils.core import process_cleanup as _process_cleanup
from core.infra.utils.core.source_text import SourceText
from core.infra.utils.core.type_utils import TypeUtils


class Io:
    """CSV / 归档 / 原子写盘（挂载 ``CsvIo`` / ``FileIo``）。"""

    write_dicts_to_csv = staticmethod(CsvIo.write_dicts_to_csv)
    read_csv_to_dicts = staticmethod(CsvIo.read_csv_to_dicts)
    dicts_to_csv_bytes = staticmethod(CsvIo.dicts_to_csv_bytes)
    csv_bytes_to_dicts = staticmethod(CsvIo.csv_bytes_to_dicts)
    write_archive = staticmethod(FileIo.write_archive)
    read_archive_files = staticmethod(FileIo.read_archive_files)
    atomic_write_bytes = staticmethod(FileIo.atomic_write_bytes)
    atomic_write_json = staticmethod(FileIo.atomic_write_json)


class Math:
    """确定性随机等数值工具。"""

    @staticmethod
    def deterministic_unit_float(*key_parts: Any) -> float:
        return DeterministicRandom.unit_float(*key_parts)


class Net:
    """HTTPS 辅助（certifi CA）。"""

    https_context = staticmethod(https_context)
    urlopen_https = staticmethod(urlopen_https)


class Process:
    """进程组 / 中断 / 监听端口（launcher、BFF、DuckDB、BE）。

    方法内转发到 ``core.process_cleanup``，便于单测 monkeypatch 实现模块。
    """

    @staticmethod
    def interrupt_requested() -> bool:
        return _process_cleanup.interrupt_requested()

    @staticmethod
    def request_interrupt() -> None:
        _process_cleanup.request_interrupt()

    @staticmethod
    def kill_process_group(pid: int, *, grace_sec: float = 5.0) -> None:
        _process_cleanup.kill_process_group(pid, grace_sec=grace_sec)

    @staticmethod
    def terminate_multiprocessing_children(*, grace_sec: float = 3.0) -> None:
        _process_cleanup.terminate_multiprocessing_children(grace_sec=grace_sec)

    @staticmethod
    def kill_pids_with_process_groups(pids, *, grace_sec: float = 5.0) -> int:
        return _process_cleanup.kill_pids_with_process_groups(
            pids, grace_sec=grace_sec
        )

    @staticmethod
    def pids_listening_on(port: int) -> list[int]:
        return _process_cleanup.pids_listening_on(port)

    @staticmethod
    def process_cmdline(pid: int) -> str:
        return _process_cleanup.process_cmdline(pid)

    @staticmethod
    def windows_new_process_group_flag() -> int:
        return _process_cleanup.windows_new_process_group_flag()

    @staticmethod
    def install_interrupt_force_exit() -> None:
        _process_cleanup.install_interrupt_force_exit()

    @staticmethod
    def interrupt_force_exit_installed() -> bool:
        return _process_cleanup.interrupt_force_exit_installed()


class Utils:
    """通用无业务工具门面（Facade）。"""

    date = DateUtils
    types = TypeUtils
    io = Io
    math = Math
    markdown = MarkdownMgr
    locale = LocaleUtils
    pkg = PkgIndex
    net = Net
    process = Process
    source = SourceText

    @staticmethod
    def is_china() -> bool:
        """本机是否在中国大陆。同 ``Utils.locale.is_china()``。"""
        return LocaleUtils.is_china()


__all__ = ["Utils"]
