#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
剧本生成服务 - 使用LLM生成故事剧本、书评广播等
"""
import json
from typing import Optional, Dict, List

# 尝试导入LLM SDK
try:
    from coze_coding_dev_sdk import LLMClient
    from coze_coding_utils.runtime_ctx.context import new_context
    from langchain_core.messages import SystemMessage, HumanMessage
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    print("Warning: LLM SDK not available, will use mock responses")


class ScriptGenerator:
    """剧本生成器"""
    
    # 剧本类型配置
    SCRIPT_TYPES = {
        'story': {
            'name': '故事剧本',
            'description': '适合儿童故事、小说改编、原创故事等，包含多角色对话和旁白',
        },
        'book_review': {
            'name': '书评广播',
            'description': '适合书籍推荐、读书心得、文学评论等，风格轻松自然',
        },
        'news': {
            'name': '新闻播报',
            'description': '适合新闻资讯、行业动态、时事评论等，风格专业正式',
        },
        'knowledge': {
            'name': '知识讲解',
            'description': '适合科普内容、课程讲解、技能分享等，风格清晰易懂',
        }
    }
    
    def __init__(self):
        if LLM_AVAILABLE:
            ctx = new_context(method="script.generate")
            self.client = LLMClient(ctx=ctx)
        else:
            self.client = None
        self.model = "doubao-seed-1-8-251228"  # 使用平衡性能模型
    
    def _get_system_prompt(self, script_type: str) -> str:
        """获取系统提示词"""
        base_prompt = """你是一位专业的剧本编剧，擅长将文本内容转换为适合音频播讲的剧本格式。

你的任务是将用户提供的原始文本转换为结构化的剧本，包含：
1. 角色设置（旁白、主要角色等）
2. 对话和旁白的合理安排
3. 适当的情感标注
4. 合理的段落划分

请严格按照指定的JSON格式输出剧本内容。"""
        
        type_prompts = {
            'story': """
故事剧本要求：
- 旁白负责场景描述、情节推进、情感渲染
- 对话要生动自然，符合角色性格
- 适当添加【音效】标记（如：[敲门声]、[脚步声]等）
- 段落之间要有节奏感，适合朗读
- 结尾要有总结或升华""",
            
            'book_review': """
书评广播要求：
- 以主持人/评论员的口吻进行
- 包含书籍介绍、精彩片段、读后感悟
- 语言亲切自然，像朋友聊天
- 适当加入互动性问题
- 结尾给出推荐理由""",
            
            'news': """
新闻播报要求：
- 开场要有导语
- 内容客观、准确、简洁
- 使用标准普通话表达
- 可添加【同期声】标记引用原话
- 结尾简短总结""",
            
            'knowledge': """
知识讲解要求：
- 开场要有吸引人的引入
- 将复杂概念简单化
- 适当使用比喻和例子
- 分点讲解，逻辑清晰
- 结尾有回顾和思考题"""
        }
        
        return base_prompt + type_prompts.get(script_type, '')
    
    def _get_user_prompt(self, text: str, script_type: str, custom_prompt: str = None) -> str:
        """获取用户提示词"""
        type_name = self.SCRIPT_TYPES.get(script_type, {}).get('name', '剧本')
        
        # 根据输入文本长度调整输出要求
        text_length = len(text)
        if text_length < 100:
            length_guidance = """
【重要】这是一段简短的输入文本，请保持输出简洁：
- 不要添加过多的开场白和结束语
- 不要扩展或添加原文没有的内容
- 保持原文的简洁风格
- 如果是对话，直接转换为对话格式即可
- 输出字数应与原文相近，不要大幅增加
"""
        elif text_length < 500:
            length_guidance = """
这是一段中等长度的文本，请适度展开：
- 可适当添加简短的开场和结尾
- 保持原文核心内容不变
- 输出字数可适当增加10%-20%
"""
        else:
            length_guidance = """
这是一段较长的文本，请完整转换：
- 确保所有重要内容都被转换
- 可适当分段增加节奏感
- 保持原文的整体结构
"""
        
        prompt = f"""请将以下文本转换为【{type_name}】格式的剧本。

{length_guidance}

原始文本（{text_length}字）：
{text}

请严格按照以下JSON格式输出：
{{
  "title": "剧本标题",
  "total_duration_estimate": 预估时长秒数,
  "characters": [
    {{"name": "角色名称", "type": "narrator/character", "description": "角色描述"}}
  ],
  "segments": [
    {{
      "id": 1,
      "type": "narration/dialogue/sound_effect",
      "character": "角色名称",
      "content": "内容文本",
      "emotion": "neutral/happy/sad/excited/calm/serious",
      "speed": 1.0,
      "pause_after": 停顿毫秒数
    }}
  ]
}}

注意：
1. narration表示旁白，dialogue表示对话，sound_effect表示音效
2. emotion可选值：neutral(平静)、happy(开心)、sad(悲伤)、excited(兴奋)、calm(冷静)、serious(严肃)
3. speed范围0.5-2.0，1.0为正常语速
4. pause_after单位为毫秒，用于控制节奏
5. 确保内容完整，不要遗漏重要信息
"""
        
        if custom_prompt:
            prompt += f"\n\n额外要求：\n{custom_prompt}"
        
        return prompt
    
    def generate_script(
        self, 
        text: str, 
        script_type: str = 'story',
        custom_prompt: str = None,
        temperature: float = 0.7
    ) -> Dict:
        """
        生成剧本
        
        Args:
            text: 原始文本内容
            script_type: 剧本类型 (story/book_review/news/knowledge)
            custom_prompt: 自定义提示词
            temperature: 创造性程度 (0-2)
        
        Returns:
            生成的剧本内容 (JSON格式)
        """
        if not LLM_AVAILABLE or self.client is None:
            return {
                'success': False,
                'error': 'LLM服务不可用，请联系管理员配置',
                'script': None
            }
        
        try:
            messages = [
                SystemMessage(content=self._get_system_prompt(script_type)),
                HumanMessage(content=self._get_user_prompt(text, script_type, custom_prompt))
            ]
            
            response = self.client.invoke(
                messages=messages,
                model=self.model,
                temperature=temperature,
                max_completion_tokens=8192
            )
            
            # 提取文本内容
            content = response.content
            if isinstance(content, list):
                # 处理多模态响应
                content = " ".join(
                    item.get("text", "") for item in content 
                    if isinstance(item, dict) and item.get("type") == "text"
                )
            
            # 尝试解析JSON
            script_data = self._parse_json_response(content)
            
            return {
                'success': True,
                'script': script_data,
                'raw_response': content,
                'model': self.model
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'script': None
            }
    
    def _parse_json_response(self, content: str) -> Dict:
        """解析JSON响应"""
        # 尝试直接解析
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            pass
        
        # 尝试提取JSON块
        import re
        json_pattern = r'\{[\s\S]*\}'
        matches = re.findall(json_pattern, content)
        
        for match in matches:
            try:
                return json.loads(match)
            except json.JSONDecodeError:
                continue
        
        # 如果都失败，返回空结构
        return {
            'title': '解析失败',
            'segments': [],
            'error': '无法解析JSON响应'
        }
    
    def regenerate_script(
        self,
        text: str,
        script_type: str,
        previous_script: Dict,
        feedback: str = None
    ) -> Dict:
        """
        重新生成剧本（基于用户反馈）
        """
        custom_prompt = f"之前的剧本版本如下，请根据用户反馈进行优化：\n\n{json.dumps(previous_script, ensure_ascii=False, indent=2)}"
        
        if feedback:
            custom_prompt += f"\n\n用户反馈：{feedback}"
        
        return self.generate_script(text, script_type, custom_prompt)
    
    def refine_segment(
        self,
        segment: Dict,
        instruction: str
    ) -> Dict:
        """
        优化单个段落
        
        Args:
            segment: 段落内容
            instruction: 优化指令
        """
        if not LLM_AVAILABLE or self.client is None:
            return segment
        
        try:
            messages = [
                SystemMessage(content="你是一位专业的剧本编辑，负责优化剧本段落的表达。保持JSON格式输出。"),
                HumanMessage(content=f"""请根据以下指令优化剧本段落：

原始段落：
{json.dumps(segment, ensure_ascii=False, indent=2)}

优化指令：{instruction}

请输出优化后的完整段落（保持相同的JSON结构）：""")
            ]
            
            response = self.client.invoke(
                messages=messages,
                model=self.model,
                temperature=0.5
            )
            
            content = response.content
            if isinstance(content, list):
                content = " ".join(
                    item.get("text", "") for item in content 
                    if isinstance(item, dict) and item.get("type") == "text"
                )
            
            return self._parse_json_response(content)
            
        except Exception as e:
            return {'error': str(e), 'original': segment}
    
# 便捷函数
def generate_script_from_text(
    text: str,
    script_type: str = 'story',
    custom_prompt: str = None
) -> Dict:
    """从文本生成剧本"""
    generator = ScriptGenerator()
    return generator.generate_script(text, script_type, custom_prompt)
