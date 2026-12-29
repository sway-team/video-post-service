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
        selectedVoiceId: null,
        activeTrack: 'all',
        audioMedias: []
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

    // 多弹窗组件会被 AppManager 覆盖根节点 ID，这里用 data-modal 定位，避免 ID 失效。
    const modalSelector = {
        character: '[data-modal="character"]',
        scriptEdit: '[data-modal="script-edit"]',
        regenerate: '[data-modal="regenerate"]'
    };

    function showOverlay(selector) {
        const $old = $(selector);
        const key = $old.data('modal') || selector;
        let $fresh = $(`[data-fresh-modal="${key}"]`);

        if (!$fresh.length) {
            $fresh = $('<div>', {
                attr: { 'data-fresh-modal': key },
                style: 'position:fixed;inset:0;z-index:1000;display:flex;align-items:center;justify-content:center;background:rgba(0,0,0,.4);visibility:visible;opacity:1;'
            }).on('mousedown mouseup', function(e) {
                if (e.target === e.currentTarget) hideOverlay(selector);
            });
            $('body').append($fresh);
        }

        const $modal = $old.find('.modal').first();
        $fresh.append($modal);
        $modal.css('transform', 'scale(1) translateY(0)');
        $old.addClass('show');
    }

    function hideOverlay(selector) {
        const $old = $(selector);
        const key = $old.data('modal') || selector;
        const $fresh = $(`[data-fresh-modal="${key}"]`);

        if ($fresh.length) {
            $old.append($fresh.find('.modal'));
            $fresh.remove();
        }
        $old.removeClass('show').css({
            display: '',
            visibility: '',
            opacity: ''
        });
    }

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
        await loadAudioMedias();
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

        // 音轨切换
        $(document).on('click', '.track-tab', function() {
            state.activeTrack = $(this).data('track') || 'all';
            applyTrackFilter();
        });

        // 音乐/音效素材选择与时间点保存
        $(document).on('change', 'select[data-field="audio_media_id"]', handleAssetMediaChange);
        $(document).on('change', 'input[data-field]', handleAssetTimeChange);
        $(document).on('click', 'button[data-action="preview-audio"]', handlePreviewAudio);

        // 人工编辑剧本
        $(document).on('click', '#btn-edit-script, #btn-edit-script-content', showEditScriptModal);
        $(document).on('click', '#btn-close-script-edit, #btn-cancel-script-edit', hideEditScriptModal);
        $(document).on('click', '#btn-save-script', saveScriptEdit);

        // 角色点击
        $(document).on('click', '.character-item', function(e) {
            if ($(e.target).closest('.character-action').length > 0) {
                const id = $(this).data('id');
                editCharacter(id);
            }
        });

        // 模态框背景点击关闭（防拖动/选中文字误关）
        AppManager.bindOverlayClose(modalSelector.character, () => hideOverlay(modalSelector.character));
        AppManager.bindOverlayClose(modalSelector.scriptEdit, () => hideOverlay(modalSelector.scriptEdit));
        AppManager.bindOverlayClose(modalSelector.regenerate, () => hideOverlay(modalSelector.regenerate));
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
        populateAssetControls();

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

    function formatMs(ms) {
        const value = Number(ms) || 0;
        if (!value) return '00:00.000';
        const totalSeconds = value / 1000;
        const minutes = Math.floor(totalSeconds / 60);
        const seconds = totalSeconds % 60;
        return `${String(minutes).padStart(2, '0')}:${seconds.toFixed(3).padStart(6, '0')}`;
    }

    function toSeconds(ms) {
        const value = Number(ms);
        return Number.isFinite(value) && value > 0 ? Number((value / 1000).toFixed(2)) : '';
    }

    // 格式化段落数据
    function formatSegments(script) {
        if (!script || !script.script_content) return [];

        const content = script.script_content;
        const segments = content.segments || [];
        const typeMeta = {
            narration: { label: '旁白', icon: 'ri-user-voice-line', speakerType: 'narrator' },
            character: { label: '角色', icon: 'ri-user-line', speakerType: 'character' },
            music: { label: '背景音乐', icon: 'ri-music-line', speakerType: 'music' },
            sound_effect: { label: '音效', icon: 'ri-volume-vibrate-line', speakerType: 'sound-effect' }
        };

        return segments.map((segment, index) => {
            const speaker = segment.speaker || segment.character || '旁白';
            const type = segment.type || (speaker === '旁白' ? 'narration' : 'character');
            const oldTrack = segment.track || (type === 'music' || type === 'sound_effect' ? type : 'voice');
            const track = oldTrack === 'voice' ? 'voice' : 'ambient';
            const meta = typeMeta[type] || typeMeta.character;
            const media = state.audioMedias.find(item => String(item.id) === String(segment.audio_media_id));

            const startMs = segment.start_ms;
            const endMs = segment.end_ms;
            const timeRange = Number.isFinite(Number(startMs)) || Number.isFinite(Number(endMs))
                ? `${formatMs(startMs)} - ${formatMs(endMs)}`
                : `段落 ${index + 1}`;

            return {
                index: index,
                speaker: speaker,
                speakerType: meta.speakerType,
                track: track,
                type: type,
                typeLabel: meta.label,
                typeIcon: meta.icon,
                content: segment.content || '',
                emotion: segment.emotion || '',
                speed: segment.speed || '',
                timeRange: timeRange,
                audioMediaId: segment.audio_media_id || '',
                audioUrl: media?.file_url || segment.audio_url || '',
                startSeconds: toSeconds(startMs),
                endSeconds: toSeconds(endMs),
                sourceStartSeconds: toSeconds(segment.source_start_ms),
                sourceEndSeconds: toSeconds(segment.source_end_ms)
            };
        });
    }

    function populateAssetControls() {
        document.querySelectorAll('select[data-field="audio_media_id"]').forEach(select => {
            const current = select.value;
            const options = state.audioMedias.map(media => {
                const label = `${media.title}（${media.duration || 0}s）`;
                return `<option value="${media.id}">${escapeHtml(label)}</option>`;
            }).join('');
            select.innerHTML = `<option value="">选择音乐/音效素材</option>${options}`;
            select.value = current;
        });
        applyTrackFilter();
    }

    function applyTrackFilter() {
        $('.track-tab').each(function() {
            $(this).toggleClass('active', ($(this).data('track') || 'all') === state.activeTrack);
        });
        $('.segment').each(function() {
            const track = $(this).data('track');
            $(this).toggle(state.activeTrack === 'all' || track === state.activeTrack);
        });
    }

    async function saveSegment(index, patch) {
        const result = await window.app.put(`/scripts/${state.scriptId}/segments/${index}`, patch);
        if (result.code == 0 && state.script?.script_content?.segments) {
            state.script.script_content.segments[index] = result.data;
        }
        return result;
    }

    async function handleAssetMediaChange() {
        const $select = $(this);
        const index = Number($select.data('segment-index'));
        const mediaId = $select.val() || null;
        const patch = { audio_media_id: mediaId, audio_url: '' };
        const media = state.audioMedias.find(item => String(item.id) === String(mediaId));

        if (media) {
            patch.audio_url = media.file_url || '';
            const $endInput = $select.closest('.segment').find('[data-field="source_end_ms"]');
            if (!$endInput.val() && media.duration) {
                patch.source_end_ms = Math.round(Number(media.duration) * 1000);
            }
        }
        await saveSegment(index, patch);
    }

    async function handleAssetTimeChange() {
        const $input = $(this);
        const index = Number($input.data('segment-index'));
        const field = $input.data('field');
        const raw = parseFloat($input.val());
        const patch = {};
        patch[field] = Number.isFinite(raw) ? Math.round(raw * 1000) : null;
        await saveSegment(index, patch);
    }

    function handlePreviewAudio() {
        const segmentEl = $(this).closest('.segment');
        const mediaId = segmentEl.find('select[data-field="audio_media_id"]').val();
        const media = state.audioMedias.find(item => String(item.id) === String(mediaId));
        if (!media?.file_url) {
            window.app?.ui?.warning?.('请先选择音乐或音效素材');
            return;
        }
        new Audio(media.file_url).play().catch(() => window.app?.ui?.error?.('试听失败'));
    }

    function showEditScriptModal() {
        if (!state.script) return;
        const content = state.script.script_content || {};
        const segments = content.segments || [];
        $('#edit-title').val(state.script.title || '');
        $('#edit-segments').val(segments.map(segment => {
            const speaker = segment.speaker || '旁白';
            return `${speaker}：${segment.content || ''}`;
        }).join('\n'));
        showOverlay(modalSelector.scriptEdit);
    }

    function hideEditScriptModal() {
        hideOverlay(modalSelector.scriptEdit);
    }

    async function saveScriptEdit() {
        const title = $('#edit-title').val().trim() || state.script.title || '未命名剧本';
        const lines = $('#edit-segments').val()
            .split(/\r?\n/)
            .map(line => line.trim())
            .filter(Boolean);

        if (!lines.length) {
            window.app?.ui?.warning?.('请至少保留一段剧本内容');
            return;
        }

        const segments = lines.map((line, index) => {
            let speaker = '旁白';
            let content = line;
            const colonIndex = line.indexOf('：');
            if (colonIndex > 0 && colonIndex <= 20) {
                speaker = line.slice(0, colonIndex).trim() || '旁白';
                content = line.slice(colonIndex + 1).trim();
            }
            return {
                id: index + 1,
                speaker: speaker,
                content: content,
                type: speaker === '旁白' ? 'narration' : 'character',
                emotion: 'neutral',
                speed: 1.0
            };
        });

        try {
            window.app?.ui?.loading?.('正在保存剧本...');
            const result = await window.app.put(`/scripts/${state.scriptId}`, {
                title: title,
                script_content: { title: title, segments: segments }
            });
            window.app?.ui?.loading?.close?.();
            if (result.code == 0) {
                hideEditScriptModal();
                window.app?.ui?.success?.('剧本保存成功');
                await loadScript();
            } else {
                window.app?.ui?.error?.(result.msg || '保存失败');
            }
        } catch (error) {
            window.app?.ui?.loading?.close?.();
            console.error('保存剧本失败:', error);
            window.app?.ui?.error?.(error.message || '保存失败，请重试');
        }
    }

    // 加载素材库中的音频，供音乐/音效段落选择
    async function loadAudioMedias() {
        try {
            const result = await window.app.get('/medias', { media_type: 'audio', page_size: 100 });
            if (result.code == 0 && Array.isArray(result.data)) {
                state.audioMedias = result.data.filter(media => {
                    const title = media.title || '';
                    return !/^(音色试听|旁白试听|角色试听|配音样本)/.test(title);
                });
            }
        } catch (error) {
            console.error('加载音频素材失败:', error);
            state.audioMedias = [];
        }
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
        showOverlay(modalSelector.character);
    }

    // 隐藏角色配置弹窗
    function hideCharacterModal() {
        hideOverlay(modalSelector.character);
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
                window.app?.ui?.error?.(result.msg || '保存失败');
            }
        } catch (error) {
            console.error('保存失败:', error);
            window.app?.ui?.error?.('保存失败');
        }
    }

    // 显示重新生成弹窗
    function showRegenerateModal() {
        showOverlay(modalSelector.regenerate);
    }

    // 隐藏重新生成弹窗
    function hideRegenerateModal() {
        hideOverlay(modalSelector.regenerate);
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
                window.app?.ui?.error?.(result.msg || '生成失败');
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
                window.app?.ui?.error?.(result.msg || '生成失败');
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
