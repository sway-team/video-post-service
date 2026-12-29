$(document).ready(function () {
    if (!window.app || !window.app.userToken) {
        window.location.href = '/app/login';
        return;
    }

    const state = {
        voices: [],
        models: null
    };

    function escapeHtml(value) {
        return String(value == null ? '' : value)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function formData($form) {
        const data = {};
        $form.serializeArray().forEach(function (item) {
            data[item.name] = item.value;
        });
        return data;
    }

    function openModal(id) {
        $(`#${id}`).addClass('show');
    }

    function closeModal(id) {
        $(`#${id}`).removeClass('show');
    }

    $(document).on('click', '#btn-show-design', function () { openModal('design-modal'); });
    $(document).on('click', '#btn-show-clone', function () { openModal('clone-modal'); });
    $(document).on('click', '[data-close]', function () { closeModal($(this).data('close')); });
    $(document).on('click', '.s-overlay', function (event) {
        if (event.target === this) closeModal($(this).attr('id'));
    });

    function updateRangeLabels() {
        $('#design-strength-value').text(parseFloat($('#design-form [name=strength]').val()).toFixed(2));
        $('#design-speed-value').text(parseFloat($('#design-form [name=speed]').val()).toFixed(2));
        $('#clone-strength-value').text(parseFloat($('#clone-form [name=strength]').val()).toFixed(2));
        $('#clone-speed-value').text(parseFloat($('#clone-form [name=speed]').val()).toFixed(2));
    }

    async function loadStatus() {
        const res = await app.get('/scripts/voices/models');
        if (res && res.code === 0) {
            state.models = res.data;
            renderStatus();
        }
    }

    function renderStatus() {
        const data = state.models;
        if (!data) {
            $('#status-list').text('模型状态加载失败');
            return;
        }
        const sidecar = data.sidecar && data.sidecar.running ? '运行中' : '未启动（首次试听时自动启动）';
        const modelItems = (data.models || []).map(function (model) {
            const status = model.exists ? '已找到' : '未找到';
            const color = model.exists ? '#16803c' : '#e60023';
            return `<div class="status-item">
                <strong>${escapeHtml(model.label)}</strong><br>
                <span style="color:${color}">${status}</span><br>
                <span class="muted">${escapeHtml(model.mode)} · ${escapeHtml(model.folder)}</span>
            </div>`;
        }).join('');
        $('#status-list').html(`
            <div class="status-item"><strong>模型目录</strong><br>${escapeHtml(data.root)}</div>
            <div class="status-item"><strong>运行时</strong><br>${escapeHtml(data.python)}</div>
            <div class="status-item"><strong>Sidecar</strong><br>${escapeHtml(sidecar)}</div>
            ${modelItems}
        `);
    }

    async function loadVoices() {
        const res = await app.get('/scripts/voices');
        if (res && res.code === 0) {
            state.voices = res.data || [];
            renderVoices();
        } else {
            $('#voice-list').text(res && res.msg ? res.msg : '音色加载失败');
        }
    }

    function sourceBadge(voice) {
        if (voice.provider === 'qwen' && voice.tts_mode === 'design') return '<span class="badge badge-qwen">AI 设计音色</span>';
        if (voice.provider === 'qwen' && voice.tts_mode === 'clone') return '<span class="badge badge-qwen">参考音频克隆</span>';
        if (voice.provider === 'qwen') return '<span class="badge badge-qwen">Qwen 自定义</span>';
        return '<span class="badge badge-edge">Edge 预设</span>';
    }

    function renderVoices() {
        $('#voice-count').text(`${state.voices.length} 个音色`);
        if (!state.voices.length) {
            $('#voice-list').html('<div class="empty-state"><i class="ri-mic-line" style="font-size:36px"></i><p>还没有音色，点击上方「设计音色」或「克隆音色」创建。</p></div>');
            return;
        }

        $('#voice-list').html(state.voices.map(function (voice) {
            const config = voice.default_config || {};
            const emotion = voice.emotion || config.emotion || 'neutral';
            const strength = voice.strength != null ? voice.strength : (config.strength != null ? config.strength : 0.5);
            const speed = config.speed || 1.0;
            const detail = voice.instruct || voice.ref_text || voice.description || '';
            const audioUrl = voice.sample_audio_url || '';
            const deleteBtn = voice.is_system ? '' : `
                <button class="btn btn-ghost" data-action="delete" data-id="${escapeHtml(voice.voice_id)}">
                    <i class="ri-delete-bin-line"></i> 删除
                </button>`;
            return `
                <div class="voice-card" data-voice-id="${escapeHtml(voice.voice_id)}">
                    <div class="voice-head">
                        <div>
                            <div class="voice-name">${escapeHtml(voice.name)}</div>
                            <div class="voice-meta">${sourceBadge(voice)} ${escapeHtml(voice.gender_name || '')}</div>
                        </div>
                    </div>
                    <div class="voice-meta">${escapeHtml(detail)}</div>
                    <div class="voice-meta muted">情绪：${escapeHtml(emotion)} · 强度：${Number(strength).toFixed(2)} · 语速：${Number(speed).toFixed(2)}</div>
                    <audio id="audio-${escapeHtml(voice.voice_id)}" ${audioUrl ? `src="${escapeHtml(audioUrl)}"` : ''} ${audioUrl ? 'controls' : 'hidden'}></audio>
                    <div class="voice-actions">
                        <select data-field="emotion">
                            <option value="neutral" ${emotion === 'neutral' ? 'selected' : ''}>平和</option>
                            <option value="warm" ${emotion === 'warm' ? 'selected' : ''}>温暖</option>
                            <option value="friendly" ${emotion === 'friendly' ? 'selected' : ''}>亲切</option>
                            <option value="professional" ${emotion === 'professional' ? 'selected' : ''}>专业</option>
                            <option value="calm" ${emotion === 'calm' ? 'selected' : ''}>沉稳</option>
                            <option value="excited" ${emotion === 'excited' ? 'selected' : ''}>热情</option>
                            <option value="emotional" ${emotion === 'emotional' ? 'selected' : ''}>感性</option>
                        </select>
                        <input type="range" min="0" max="1" step="0.05" data-field="strength" value="${Number(strength).toFixed(2)}" title="情绪强度">
                        <input type="range" min="0.7" max="1.4" step="0.05" data-field="speed" value="${Number(speed).toFixed(2)}" title="语速">
                        <button class="btn btn-primary" data-action="preview" data-id="${escapeHtml(voice.voice_id)}">
                            <i class="ri-play-circle-line"></i> 试听
                        </button>
                        ${deleteBtn}
                    </div>
                </div>`;
        }).join(''));
    }

    $('#design-form').on('submit', async function (event) {
        event.preventDefault();
        const data = formData($(this));
        data.strength = parseFloat(data.strength || 0.5);
        data.speed = parseFloat(data.speed || 1.0);
        const res = await app.post('/scripts/voices/design', data);
        if (res && res.code === 0) {
            app.ui.success('设计音色已创建');
            $(this)[0].reset();
            updateRangeLabels();
            closeModal('design-modal');
            await loadVoices();
        } else {
            app.ui.error(res && res.msg ? res.msg : '创建失败');
        }
    });

    $('#clone-form').on('submit', async function (event) {
        event.preventDefault();
        const $form = $(this);
        const file = $form.find('[name=reference_audio]')[0].files[0];
        if (!file) {
            app.ui.error('请选择参考音频');
            return;
        }
        const form = new FormData();
        $form.serializeArray().forEach(function (item) {
            form.append(item.name, item.value);
        });
        form.append('reference_audio', file);
        const res = await app.post('/scripts/voices/clone', form);
        if (res && res.code === 0) {
            app.ui.success('克隆音色已创建');
            $(this)[0].reset();
            updateRangeLabels();
            closeModal('clone-modal');
            await loadVoices();
        } else {
            app.ui.error(res && res.msg ? res.msg : '创建失败');
        }
    });

    $('#voice-list').on('click', '[data-action="preview"]', async function () {
        const $btn = $(this);
        const voiceId = $btn.data('id');
        const $card = $btn.closest('.voice-card');
        const payload = {
            emotion: $card.find('[data-field=emotion]').val(),
            strength: parseFloat($card.find('[data-field=strength]').val()),
            speed: parseFloat($card.find('[data-field=speed]').val()),
            text: ''
        };
        $btn.prop('disabled', true).html('<i class="ri-loader-4-line"></i> 合成中...');
        try {
            const res = await app.post(`/scripts/voices/${encodeURIComponent(voiceId)}/preview`, payload);
            if (res && res.code === 0) {
                const $audio = $(`#audio-${CSS.escape(voiceId)}`);
                $audio.attr('src', res.data.audio_url).prop('hidden', false)[0].play();
                app.ui.success('试听音频已生成');
                await loadVoices();
            } else {
                app.ui.error(res && res.msg ? res.msg : '试听失败');
            }
        } finally {
            $btn.prop('disabled', false).html('<i class="ri-play-circle-line"></i> 试听');
        }
    });

    $('#voice-list').on('click', '[data-action="delete"]', async function () {
        const voiceId = $(this).data('id');
        if (!confirm('确定删除这个音色吗？参考音频也会一并删除。')) return;
        const res = await app.delete(`/scripts/voices/${encodeURIComponent(voiceId)}`);
        if (res && res.code === 0) {
            app.ui.success('音色已删除');
            await loadVoices();
        } else {
            app.ui.error(res && res.msg ? res.msg : '删除失败');
        }
    });

    $('input[type=range]').on('input', updateRangeLabels);
    updateRangeLabels();
    loadStatus();
    loadVoices();
});
