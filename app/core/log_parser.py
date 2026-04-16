"""
日志解析模块

提供日志切片、编码检测和预处理功能
"""

import re
from typing import List, Generator
from dataclasses import dataclass
import chardet


@dataclass
class LogFragment:
    """日志片段数据类
    
    表示一个独立的日志片段，包含原始内容和元数据
    """
    index: int
    content: str
    timestamp: str = ""
    level: str = ""
    source: str = ""


class LogParser:
    """日志解析器类
    
    负责将原始日志文本切分为可处理的片段
    支持多种切片策略，按优先级依次尝试
    """
    
    # 时间戳正则表达式（匹配常见格式）
    TIMESTAMP_PATTERNS = [
        r'\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}[.,]?\d*',  # 2024-01-01 12:00:00.000
        r'\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2}',         # 2024/01/01 12:00:00
        r'\d{2}-\d{2}-\d{4}\s+\d{2}:\d{2}:\d{2}',         # 01-01-2024 12:00:00
        r'\[\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}\.?\d*\]',  # [2024-01-01T12:00:00.000]
        r'\d{4}\d{2}\d{2}\s+\d{2}:\d{2}:\d{2}',           # 20240101 12:00:00
    ]
    
    def __init__(self, chunk_size: int = 8192):
        """初始化日志解析器
        
        Args:
            chunk_size: 大文件分块读取大小（字节）
        """
        self.chunk_size = chunk_size
        self.timestamp_regex = re.compile(
            '|'.join(f'({p})' for p in self.TIMESTAMP_PATTERNS),
            re.MULTILINE
        )
    
    def detect_encoding(self, content: bytes) -> str:
        """检测字节内容的编码格式
        
        Args:
            content: 原始字节内容
            
        Returns:
            检测到的编码格式（如 'utf-8', 'gbk' 等）
        """
        result = chardet.detect(content)
        encoding = result.get('encoding', 'utf-8')
        confidence = result.get('confidence', 0)
        
        # 如果置信度低，默认使用utf-8
        if confidence < 0.5 or encoding is None:
            return 'utf-8'
        
        # 统一处理GB系列编码
        if encoding.lower() in ['gb2312', 'gbk', 'gb18030']:
            return 'gb18030'
        
        return encoding
    
    def decode_content(self, content: bytes) -> str:
        """将字节内容解码为字符串
        
        自动检测编码并处理解码错误
        
        Args:
            content: 原始字节内容
            
        Returns:
            解码后的字符串
        """
        encoding = self.detect_encoding(content)
        
        try:
            return content.decode(encoding, errors='replace')
        except (UnicodeDecodeError, LookupError):
            # 如果检测的编码失败，尝试常用编码
            for enc in ['utf-8', 'gb18030', 'latin-1']:
                try:
                    return content.decode(enc, errors='replace')
                except UnicodeDecodeError:
                    continue
        
        # 最终回退：使用utf-8并替换错误字符
        return content.decode('utf-8', errors='replace')
    
    def split_by_newline(self, text: str) -> List[str]:
        """按换行符分割日志
        
        处理Windows(\r\n)和Unix(\n)换行符
        
        Args:
            text: 日志文本
            
        Returns:
            分割后的行列表
        """
        # 统一换行符
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        lines = text.split('\n')
        # 过滤空行但保留有意义的空行结构
        return [line for line in lines if line.strip()]
    
    def split_by_timestamp(self, text: str) -> List[str]:
        """按时间戳分割日志
        
        当没有换行符或换行符分割效果不佳时使用
        
        Args:
            text: 日志文本
            
        Returns:
            分割后的片段列表
        """
        # 查找所有时间戳位置
        matches = list(self.timestamp_regex.finditer(text))
        
        if len(matches) <= 1:
            # 时间戳少于2个，无法按时间戳分割
            return [text] if text.strip() else []
        
        fragments = []
        for i, match in enumerate(matches):
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            fragment = text[start:end].strip()
            if fragment:
                fragments.append(fragment)
        
        return fragments
    
    def split_by_prefixes(self, text: str, prefixes: List[str]) -> List[str]:
        """按前缀集合分割日志
        
        当其他方法都失败时，使用配置的前缀进行分割
        
        Args:
            text: 日志文本
            prefixes: 前缀列表（如 ["Logic SQL:", "Actual SQL:"]）
            
        Returns:
            分割后的片段列表
        """
        if not prefixes:
            return [text] if text.strip() else []
        
        # 构建前缀匹配正则
        escaped_prefixes = [re.escape(p) for p in prefixes]
        pattern = '|'.join(f'({p})' for p in escaped_prefixes)
        regex = re.compile(pattern)
        
        matches = list(regex.finditer(text))
        
        if len(matches) <= 1:
            return [text] if text.strip() else []
        
        fragments = []
        for i, match in enumerate(matches):
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            fragment = text[start:end].strip()
            if fragment:
                fragments.append(fragment)
        
        return fragments
    
    def parse(self, text: str, match_prefixes: List[str] = None) -> List[LogFragment]:
        """解析日志文本为片段列表
        
        按优先级依次尝试：换行分割 -> 时间戳分割 -> 前缀分割
        
        Args:
            text: 日志文本
            match_prefixes: 用于分割的前缀集合
            
        Returns:
            日志片段对象列表
        """
        if not text or not text.strip():
            return []
        
        fragments = []
        
        # 策略1：按换行分割
        lines = self.split_by_newline(text)
        
        if len(lines) > 1:
            # 换行分割成功
            for i, line in enumerate(lines):
                timestamp = self._extract_timestamp(line)
                fragments.append(LogFragment(
                    index=i,
                    content=line,
                    timestamp=timestamp
                ))
        else:
            # 策略2：按时间戳分割
            timestamp_fragments = self.split_by_timestamp(text)
            
            if len(timestamp_fragments) > 1:
                for i, fragment in enumerate(timestamp_fragments):
                    timestamp = self._extract_timestamp(fragment)
                    fragments.append(LogFragment(
                        index=i,
                        content=fragment,
                        timestamp=timestamp
                    ))
            else:
                # 策略3：按前缀集合分割
                if match_prefixes:
                    prefix_fragments = self.split_by_prefixes(text, match_prefixes)
                    for i, fragment in enumerate(prefix_fragments):
                        fragments.append(LogFragment(
                            index=i,
                            content=fragment
                        ))
                else:
                    # 无法分割，作为单个片段
                    fragments.append(LogFragment(
                        index=0,
                        content=text.strip()
                    ))
        
        return fragments
    
    def _extract_timestamp(self, text: str) -> str:
        """从文本中提取时间戳
        
        Args:
            text: 日志文本
            
        Returns:
            提取到的时间戳字符串，未找到返回空字符串
        """
        match = self.timestamp_regex.search(text)
        return match.group(0) if match else ""
    
    def parse_file_stream(self, file_path: str, match_prefixes: List[str] = None) -> Generator[LogFragment, None, None]:
        """流式解析大文件
        
        分块读取文件，避免内存溢出
        
        Args:
            file_path: 文件路径
            match_prefixes: 用于分割的前缀集合
            
        Yields:
            日志片段对象
        """
        buffer = ""
        index = 0
        
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(self.chunk_size)
                if not chunk:
                    break
                
                # 解码当前块
                text_chunk = self.decode_content(chunk)
                buffer += text_chunk
                
                # 尝试分割缓冲区
                lines = self.split_by_newline(buffer)
                
                # 保留最后一行（可能不完整）
                if len(lines) > 1:
                    for line in lines[:-1]:
                        if line.strip():
                            timestamp = self._extract_timestamp(line)
                            yield LogFragment(
                                index=index,
                                content=line,
                                timestamp=timestamp
                            )
                            index += 1
                    buffer = lines[-1]
            
            # 处理剩余内容
            if buffer.strip():
                timestamp = self._extract_timestamp(buffer)
                yield LogFragment(
                    index=index,
                    content=buffer,
                    timestamp=timestamp
                )
