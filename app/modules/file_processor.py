"""
文件处理模块
支持：
- 批量 .txt/.log 文件
- UTF-8/GBK 自动编码检测
- ≤100MB 大文件分块流式处理
"""
import os
import chardet
from typing import List, Dict, Any, Optional, Tuple, BinaryIO
from io import StringIO


class FileProcessor:
    """文件处理器 - 负责文件上传、编码检测、大文件分块处理"""

    SUPPORTED_EXTENSIONS = {'.txt', '.log'}
    MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB
    CHUNK_SIZE = 1024 * 1024  # 1MB per chunk

    def __init__(self, chunk_size: int = CHUNK_SIZE):
        self.chunk_size = chunk_size

    def detect_encoding(self, file_content: bytes) -> str:
        """自动检测文件编码"""
        result = chardet.detect(file_content[:10000])
        encoding = result.get('encoding', 'utf-8')

        # 兼容处理
        encoding_map = {
            'GB2312': 'gbk',
            'GB18030': 'gbk',
            'windows-1252': 'gbk',
            'ISO-8859-1': 'utf-8',
        }
        return encoding_map.get(encoding, encoding) or 'utf-8'

    def decode_content(self, file_content: bytes) -> Tuple[str, str]:
        """解码文件内容为字符串"""
        # 尝试多种编码
        encodings = [self.detect_encoding(file_content), 'utf-8', 'gbk', 'latin1']

        for encoding in encodings:
            try:
                return file_content.decode(encoding), encoding
            except (UnicodeDecodeError, LookupError):
                continue

        # 兜底：忽略错误
        return file_content.decode('utf-8', errors='ignore'), 'utf-8-sig'

    def validate_file(self, filename: str, file_size: int) -> Dict[str, Any]:
        """验证文件合法性"""
        result = {
            'valid': True,
            'errors': []
        }

        ext = os.path.splitext(filename)[1].lower()
        if ext not in self.SUPPORTED_EXTENSIONS:
            result['valid'] = False
            result['errors'].append(f"不支持的文件格式: {ext}，仅支持 {self.SUPPORTED_EXTENSIONS}")

        if file_size > self.MAX_FILE_SIZE:
            result['valid'] = False
            result['errors'].append(f"文件过大: {file_size / 1024 / 1024:.1f}MB，最大支持100MB")

        return result

    def process_file_stream(self, file_obj: BinaryIO, filename: str) -> Dict[str, Any]:
        """
        流式处理大文件
        分块读取，避免内存溢出
        """
        file_size = file_obj.seek(0, os.SEEK_END)
        file_obj.seek(0)

        validation = self.validate_file(filename, file_size)
        if not validation['valid']:
            return {
                'success': False,
                'errors': validation['errors'],
                'content': ''
            }

        chunks = []
        bytes_read = 0

        while bytes_read < file_size:
            chunk = file_obj.read(min(self.chunk_size, file_size - bytes_read))
            if not chunk:
                break
            chunks.append(chunk)
            bytes_read += len(chunk)

        full_content = b''.join(chunks)
        decoded_content, encoding = self.decode_content(full_content)

        return {
            'success': True,
            'content': decoded_content,
            'encoding': encoding,
            'file_size': file_size,
            'filename': filename
        }

    def process_files_batch(self, files: List[Tuple[BinaryIO, str]]) -> Dict[str, Any]:
        """批量处理文件"""
        results = {
            'success': True,
            'contents': [],
            'errors': []
        }

        for file_obj, filename in files:
            try:
                result = self.process_file_stream(file_obj, filename)
                if result['success']:
                    results['contents'].append({
                        'filename': filename,
                        'content': result['content']
                    })
                else:
                    results['errors'].extend(result['errors'])
                    results['success'] = False
            except Exception as e:
                results['errors'].append(f"处理文件 {filename} 失败: {str(e)}")
                results['success'] = False

        return results
