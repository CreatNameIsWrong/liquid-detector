# -*- coding: utf-8 -*-
"""Model 层异常类型。纯 Python，无任何 tkinter 依赖。"""
from __future__ import annotations


class ValidationError(ValueError):
    """业务校验失败（可直接展示给用户的中文消息）。"""


class SettingsError(ValueError):
    """配置校验失败。"""


class ConfigurationError(ValueError):
    """运行配置无法创建图像源/算法客户端。"""


class ImageSourceError(Exception):
    """图像源异常。"""


class AlgorithmError(Exception):
    """算法服务异常基类。"""


class AlgorithmConnectionError(AlgorithmError):
    """算法服务无法连接。"""


class AlgorithmTimeoutError(AlgorithmError):
    """算法服务请求超时。"""


class AlgorithmResponseError(AlgorithmError):
    """算法服务 HTTP/JSON/业务码异常。"""


class InvalidAlgorithmDataError(AlgorithmError):
    """算法返回的数据缺字段或字段非法。"""
