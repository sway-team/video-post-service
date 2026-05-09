/**
 * 剧本详情页 - 组件化模式
 */
$(function() {
    'use strict';

    // 状态管理
    let state = {
        scriptId: null,
        script: null,
        characters: [],
        voices: [],
        selectedCharacterId: null,
        selectedVoiceId: null
    };

    // 类型配置
    const typeConfig = {
        story: { name: '故事剧本', icon: 'ri-book-open-line' },
        book_review: { name: '书评广播', icon: 'ri-book-line' },
        news: { name: '新闻播报', icon: 'ri-newspaper-line' },
        knowledge: { name: '知识讲解', icon: 'ri-briefcase-line' }
    };

    // 状态配置
    const statusConfig = {
        draft: { name: '草稿', class: 'draft' },
        ready: { name: '待生成', class: 'ready' },
        producing: { name: '生成中', class: 'producing' },
        completed: { name: '已完成', class: 'completed' },
        failed: { name: '失败', class: 'failed' }
    };

    // 获取剧本 ID
    const urlParams = new URLSearchParams(window.location.search);
    state.scriptId = urlParams.get('id');

    if (!state.scriptId) {
        window.location.href = '/app/scripts';
        return;
    }

    // 初始化
    async function init() {
        console.log('剧本详情页面初始化...');

        if (!window.app) {
            console.error('AppManager 未初始化');
            return;
        }

        if (!window.app.userToken) {
            window.location.href = '/app/login';
            return;
        }

        await window.app.start();

        // 加载数据
        await loadScript();
        await loadVoices();

        // 绑定事件
        bindEvents();
    }

    // 绑定事件
    function bindEvents() {
        // 返回
        $(document).on('click', '#btn-back', function() {
            window.location.href = '/app/scripts';
        });

        // 重新生成
        $(document).on('click', '#btn-regenerate', showRegenerateModal);
        $(document).on('click', '#btn-close-regenerate, #btn-cancel-regenerate', hideRegenerateModal);
        $(document).on('click', '#btn-confirm-regenerate', handleRegenerate);

        // 生成音频
        $(document).on('click', '#btn-generate-audio', handleGenerateAudio);
        $(document).on('click', '#btn-play', handlePlayAudio);
        $(document).on('click', '#btn-download', handleDownloadAudio);

        // 角色配置
        $(document).on('click', '#btn-add-character', showCharacterModal);
        $(document).on('click', '#btn-close-character, #btn-cancel-character', hideCharacterModal);
        $(document).on('click', '#btn-save-character', saveCharacterVoice);

        // 角色点击
        $(document).on('click', '.character-item', function(e) {
            if ($(e.target).closest('.character-action').length > 0) {
                const id = $(this).data('id');
                editCharacter(id);
            }
        });

        // 模态框背景点击关闭
        $(document).on('click', '.modal-overlay', function(e) {
            if (e.target === this) {
                $(this).removeClass('show');
            }
        });
    }

    // 加载剧本详情
    async function loadScript() {
        try {
            const result = await window.app.get(`/scripts/${state.scriptId}`);
            if (result.code == 0 && result.data) {
                state.script = result.data;
                state.characters = result.data.characters || [];

                // ✅ 使用 reloadById 刷新页面各组件
                refreshComponents();
            } else {
                window.app?.ui?.error?.('加载剧本失败');
                setTimeout(() => {
                    window.location.href = '/app/scripts';
                }, 1500);
            }
        } catch (error) {
            console.error('加载剧本失败:', error);
            if (error instanceof AuthError) {
                window.location.href = '/app/login';
            } else {
                window.app?.ui?.error?.('加载剧本失败');
            }
        }
    }

    // 刷新所有组件
    function refreshComponents() {
        const script = state.script;
        if (!script) return;

        // 刷新头部
        window.app.reloadById('script-detail-header', {
            title: script.title || '剧本详情',
            subtitle: '配置角色音色并生成播客音频'
        });

        // 刷新剧本内容
        const typeInfo = typeConfig[script.script_type] || { name: '故事剧本', icon: 'ri-file-text-line' };
        const statusInfo = statusConfig[script.status] || { name: '未知', class: '' };

        const segments = formatSegments(script);
        window.app.reloadById('script-detail-content', {
            typeName: typeInfo.name,
            typeIcon: typeInfo.icon,
            status: statusInfo.class,
            statusName: statusInfo.name,
            segments: segments
        });

        // 刷新角色列表
        window.app.reloadById('script-detail-characters', {
            characters: state.characters.map(char => ({
                id: char.id,
                name: char.character_name,
                type: char.character_type === 'narrator' ? 'narrator' : 'character',
                voiceName: char.voice_name || '未配置音色'
            }))
        });

        // 刷新音频状态
        updateAudioStatus();
    }

    // 格式化段落数据
    function formatSegments(script) {
        if (!script || !script.script_content) return [];

        const content = script.script_content;
        const segments = content.segments || [];

        return segments.map((segment, index) => {
            const speaker = segment.speaker || '旁白';
            const isNarrator = speaker === '旁白' || segment.type === 'narration';

            return {
                index: index,
                speaker: speaker,
                speakerType: isNarrator ? 'narrator' : 'character',
                content: segment.content || '',
                startTime: `段落 ${index + 1}`
            };
        });
    }

    // 加载音色列表
    async function loadVoices() {
        try {
            const result = await window.app.get('/scripts/voices');
            if (result.code == 0 && result.data) {
                state.voices = result.data;
            }
        } catch (error) {
            console.error('加载音色失败:', error);
            // 使用默认音色
            state.voices = [
                { voice_id: 'default_male', name: '默认男声', description: '标准男声', gender: 'male' },
                { voice_id: 'default_female', name: '默认女声', description: '标准女声', gender: 'female' },
                { voice_id: 'narrator', name: '旁白', description: '叙述性音色', gender: 'neutral' }
            ];
        }
    }

    // 更新音频状态
    function updateAudioStatus() {
        const script = state.script;
        const audioTask = script?.audio_task;

        if (!audioTask) {
            window.app.reloadById('script-detail-audio', {
                audioIconClass: 'none',
                audioIcon: 'ri-volume-up-line',
                audioStatus: '暂无音频',
                audioDesc: '配置角色音色后生成播客音频',
                hasAudio: false,
                isGenerating: false
            });
            return;
        }

        const status = audioTask.status;

        if (status === 'pending' || status === 'processing') {
            window.app.reloadById('script-detail-audio', {
                audioIconClass: 'generating',
                audioIcon: 'ri-loader-line',
                audioStatus: '音频生成中...',
                audioDesc: audioTask.progress || '准备中',
                hasAudio: false,
                isGenerating: true,
                progress: audioTask.progress_percent || 0,
                progressText: audioTask.progress || '生成中...'
            });

            // 轮询状态
            setTimeout(loadScript, 3000);
        } else if (status === 'completed') {
            window.app.reloadById('script-detail-audio', {
                audioIconClass: 'ready',
                audioIcon: 'ri-check-line',
                audioStatus: '音频已就绪',
                audioDesc: `时长: ${audioTask.duration || '0:00'}`,
                hasAudio: true,
                isGenerating: false
            });
        } else if (status === 'failed') {
            window.app.reloadById('script-detail-audio', {
                audioIconClass: 'none',
                audioIcon: 'ri-error-warning-line',
                audioStatus: '生成失败',
                audioDesc: audioTask.error || '请重试',
                hasAudio: false,
                isGenerating: false
            });
        }
    }

    // 显示角色配置弹窗
    function showCharacterModal(characterId = null) {
        state.selectedCharacterId = characterId;

        const character = characterId ? state.characters.find(c => c.id === characterId) : null;
        
        if (character) {
            $('#character-modal-title').text('配置角色音色');
            $('#character-name').val(character.character_name).prop('readonly', true);
            state.selectedVoiceId = character.voice_id;
        } else {
            $('#character-modal-title').text('添加角色');
            $('#character-name').val('').prop('readonly', false);
            state.selectedVoiceId = null;
        }

        renderVoiceList();
        $('#character-modal').addClass('show');
    }

    // 隐藏角色配置弹窗
    function hideCharacterModal() {
        $('#character-modal').removeClass('show');
        state.selectedCharacterId = null;
        state.selectedVoiceId = null;
    }

    // 编辑角色
    function editCharacter(id) {
        const character = state.characters.find(c => c.id === id);
        if (character) {
            showCharacterModal(id);
        }
    }

    // 渲染音色列表
    function renderVoiceList() {
        const voices = state.voices;
        const selectedId = state.selectedVoiceId;

        const html = voices.map(voice => `
            <div class="voice-item ${voice.voice_id === selectedId ? 'selected' : ''}" data-voice-id="${voice.voice_id}">
                <div class="voice-radio"></div>
                <div class="voice-info">
                    <div class="voice-name">${escapeHtml(voice.name)}</div>
                    <div class="voice-desc">${escapeHtml(voice.description || '')}</div>
                </div>
            </div>
        `).join('');

        $('#voice-list').html(html);

        // 绑定点击
        $('#voice-list .voice-item').on('click', function() {
            const voiceId = $(this).data('voice-id');
            state.selectedVoiceId = voiceId;
            $('.voice-item').removeClass('selected');
            $(this).addClass('selected');
        });
    }

    // 保存角色音色配置
    async function saveCharacterVoice() {
        const voiceId = state.selectedVoiceId;
        const characterName = $('#character-name').val().trim();

        if (!voiceId) {
            window.app?.ui?.warning?.('请选择音色');
            return;
        }

        const voice = state.voices.find(v => v.voice_id === voiceId);
        if (!voice) return;

        const data = {
            voice_id: voiceId,
            voice_name: voice.name,
            character_name: characterName
        };

        try {
            let result;
            if (state.selectedCharacterId) {
                // 更新现有角色
                result = await window.app.put(`/scripts/${state.scriptId}/characters/${state.selectedCharacterId}`, data);
            } else {
                // 创建新角色
                data.character_type = 'character';
                result = await window.app.post(`/scripts/${state.scriptId}/characters`, data);
            }

            if (result.code == 0) {
                hideCharacterModal();
                window.app?.ui?.success?.(state.selectedCharacterId ? '保存成功' : '角色添加成功');
                loadScript();
            } else {
                window.app?.ui?.error?.(result.message || '保存失败');
            }
        } catch (error) {
            console.error('保存失败:', error);
            window.app?.ui?.error?.('保存失败');
        }
    }

    // 显示重新生成弹窗
    function showRegenerateModal() {
        $('#regenerate-modal').addClass('show');
    }

    // 隐藏重新生成弹窗
    function hideRegenerateModal() {
        $('#regenerate-modal').removeClass('show');
        $('#regenerate-feedback').val('');
    }

    // 处理重新生成
    async function handleRegenerate() {
        const feedback = $('#regenerate-feedback').val().trim();

        window.app?.ui?.loading?.('正在重新生成剧本...');

        const data = {};
        if (feedback) {
            data.feedback = feedback;
        }

        try {
            const result = await window.app.post(`/scripts/${state.scriptId}/regenerate`, data);
            window.app?.ui?.loading?.close?.();
            if (result.code == 0) {
                hideRegenerateModal();
                window.app?.ui?.success?.('剧本重新生成成功');
                loadScript();
            } else {
                window.app?.ui?.error?.(result.message || '生成失败');
            }
        } catch (error) {
            window.app?.ui?.loading?.close?.();
            console.error('重新生成失败:', error);
            window.app?.ui?.error?.(error.message || '生成失败');
        }
    }

    // 处理生成音频
    async function handleGenerateAudio() {
        // 检查是否所有角色都配置了音色
        const unconfiguredCharacters = state.characters.filter(c => !c.voice_id);
        if (unconfiguredCharacters.length > 0) {
            window.app?.ui?.warning?.(`请先为以下角色配置音色: ${unconfiguredCharacters.map(c => c.character_name).join(', ')}`);
            return;
        }

        window.app?.ui?.loading?.('正在生成音频，请稍候...');

        try {
            const result = await window.app.post(`/scripts/${state.scriptId}/generate-audio`, {});
            window.app?.ui?.loading?.close?.();
            if (result.code == 0) {
                window.app?.ui?.success?.('音频生成已启动');
                loadScript();
            } else {
                window.app?.ui?.error?.(result.message || '生成失败');
            }
        } catch (error) {
            window.app?.ui?.loading?.close?.();
            console.error('生成失败:', error);
            window.app?.ui?.error?.(error.message || '生成失败');
        }
    }

    // 播放音频
    function handlePlayAudio() {
        const audioUrl = state.script?.audio_task?.audio_url;
        if (!audioUrl) {
            window.app?.ui?.warning?.('音频未就绪');
            return;
        }

        const audio = new Audio(audioUrl);
        audio.play().catch(error => {
            console.error('播放失败:', error);
            window.app?.ui?.error?.('播放失败');
        });
    }

    // 下载音频
    function handleDownloadAudio() {
        const audioUrl = state.script?.audio_task?.audio_url;
        const filename = `${state.script?.title || 'audio'}.mp3`;

        if (!audioUrl) {
            window.app?.ui?.warning?.('音频未就绪');
            return;
        }

        const link = document.createElement('a');
        link.href = audioUrl;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    }

    // HTML 转义
    function escapeHtml(text) {
        if (text === null || text === undefined) return '';
        const div = document.createElement('div');
        div.textContent = String(text);
        return div.innerHTML;
    }

    // 导出全局函数
    window.showCharacterModal = showCharacterModal;
    window.editCharacter = editCharacter;

    // 初始化
    init();
});
