/**
 * 素材库页面
 */
$(function() {
    'use strict';

    // 全局变量
    let currentFolderId = null;
    let currentPage = 1;
    const pageSize = 20;
    let selectedFiles = [];
    let selectedMedias = [];
    let currentKeyword = '';

    // 给站内 /api/... 文件地址补上 token，img/video/audio 标签无法自定义请求头
    function withAuth(url) {
        if (!url) return '';
        if (url.indexOf('/api/') !== 0) return url;
        const token = window.app && window.app.userToken;
        if (!token || url.indexOf('token=') !== -1) return url;
        return url + (url.indexOf('?') === -1 ? '?' : '&') + 'token=' + encodeURIComponent(token);
    }

    // 页面初始化
    async function init() {
        console.log('素材管理页面初始化...');

        if (!window.app.userToken) {
            window.location.href = '/app/login';
            return;
        }

        await window.app.start();

        // 加载数据
        loadFolders();
        loadMedias();

        // 绑定事件
        bindEvents();
    }

    // 绑定事件
    function bindEvents() {
        // 上传按钮 - 使用事件委托
        $(document).on('click', '#btn-upload, #btn-upload-empty', function(e) {
            console.log('点击上传按钮', e.target.id);
            showUploadModal();
        });

        // 文件选择 - 使用事件委托
        $(document).on('change', '#file-input', handleFileSelect);

        // 拖放区域点击（非按钮区域）- 使用事件委托
        $(document).on('click', '#upload-dropzone', function(e) {
            console.log('点击拖放区域', e.target.id, e.target.tagName);
            // 阻止事件冒泡，避免循环
            e.stopPropagation();
        });

        // 选择文件按钮 - 关键！阻止冒泡
        $(document).on('click', '#btn-select-file', function(e) {
            console.log('点击选择文件按钮');
            e.preventDefault();
            e.stopPropagation();
            $('#file-input').click();
        });

        // 拖放功能 - 使用 jQuery 事件委托
        $(document).on('dragenter dragover dragleave drop', '#upload-dropzone', function(e) {
            e.preventDefault();
            e.stopPropagation();
            
            if (e.type === 'dragenter' || e.type === 'dragover') {
                $(this).css({
                    'border-color': '#91918c',
                    'background': '#f6f6f3'
                });
            } else if (e.type === 'dragleave') {
                $(this).css({
                    'border-color': '#e5e5e0',
                    'background': 'transparent'
                });
            } else if (e.type === 'drop') {
                $(this).css({
                    'border-color': '#e5e5e0',
                    'background': 'transparent'
                });
                var files = e.originalEvent.dataTransfer.files;
                addFiles(files);
            }
        });

        // 上传按钮 - 使用事件委托
        $(document).on('click', '#btn-start-upload', startUpload);
        $(document).on('click', '#btn-cancel-upload, #btn-close-upload', function() {
            clearFileList();
            hideUploadModal();
        });
        $(document).on('click', '#btn-clear-files', clearFileList);

        // 创建文件夹按钮
        $(document).on('click', '#btn-create-folder', showCreateFolderModal);
        $(document).on('click', '#btn-create', createFolder);
        $(document).on('click', '#btn-cancel, #btn-close-modal', hideCreateFolderModal);

        // 搜索框
        $(document).on('input', '#medias-search-input', function() {
            var timeout = null;
            clearTimeout(timeout);
            timeout = setTimeout(function() {
                currentKeyword = $(this).val().trim();
                currentPage = 1;
                loadMedias();
            }.bind(this), 500);
        });

        // 文件夹选择
        $(document).on('click', '.folder-item[data-id]', function(){
            var node = $(this)
            currentFolderId = node.data('id') || null;
            if (currentFolderId) {
                currentFolderId = parseInt(currentFolderId);
            }
            currentPage = 1;
            loadFolders();
            loadMedias();
        });

        // 文件夹删除
        $(document).on('click', '.btn-delete-folder', function(e) {
            e.stopPropagation();
            var folderId = $(this).data('id');
            if (folderId) deleteFolder(folderId);
        });
        
        // 移动端文件夹面板切换
        $(document).on('click', '#folder-toggle-btn', function() {
            $('.folder-panel').addClass('open');
            $('#folder-mobile-overlay').addClass('active');
        });
        
        // 点击遮罩关闭
        $(document).on('click', '#folder-mobile-overlay', function() {
            $('.folder-panel').removeClass('open');
            $('#folder-mobile-overlay').removeClass('active');
        });
        
        // 移动端点击文件夹后关闭面板
        $(document).on('click', '.folder-item[data-id]', function(){
            if (window.innerWidth <= 768) {
                $('.folder-panel').removeClass('open');
                $('#folder-mobile-overlay').removeClass('active');
            }
            var node = $(this)
            currentFolderId = node.data('id') || null;
            if (currentFolderId) {
                currentFolderId = parseInt(currentFolderId);
            }
            currentPage = 1;
            loadFolders();
            loadMedias();
        });

        // 预览弹窗 - 使用事件委托
        $(document).on('click', '#btn-close-preview', closePreview);
        AppManager.bindOverlayClose('#preview-modal', closePreview);
        AppManager.bindOverlayClose('#upload-modal', hideUploadModal);
        AppManager.bindOverlayClose('#create-folder-modal', hideCreateFolderModal);

        // 卡片点击
        $(document).on('click', '.media-card', function(e) {
            var mediaId = $(this).data('id');
            if (mediaId) previewMedia(mediaId);
        });

        // 分页
        $(document).on('click', '.pagination-btn[data-page]', function() {
            var page = parseInt($(this).data('page'));
            if (!isNaN(page)) {
                goToPage(page);
            }
        });

        // 素材拖拽
        $(document).on('dragstart', '.media-card[draggable="true"]', function(e) {
            var mediaId = $(this).data('id');
            e.originalEvent.dataTransfer.setData('mediaId', mediaId);
            e.originalEvent.dataTransfer.effectAllowed = 'move';
            $(this).addClass('dragging');
        });
        $(document).on('dragend', '.media-card[draggable="true"]', function(e) {
            $(this).removeClass('dragging');
            $('.folder-item').removeClass('drag-over');
        });

        // 文件夹拖放
        $(document).on('dragover', '.folder-item[data-id]:not([data-id="0"])', function(e) {
            e.preventDefault();
            $(this).addClass('drag-over');
        });
        $(document).on('dragleave', '.folder-item[data-id]:not([data-id="0"])', function(e) {
            $(this).removeClass('drag-over');
        });
        $(document).on('drop', '.folder-item[data-id]:not([data-id="0"])', function(e) {
            e.preventDefault();
            $(this).removeClass('drag-over');
            var folderId = $(this).data('id');
            var mediaId = e.originalEvent.dataTransfer.getData('mediaId');
            if (mediaId && folderId) {
                moveMediaToFolder(mediaId, folderId);
            }
        });

        // 素材操作按钮
        $(document).on('click', '.media-card .btn-delete', function(e) {
            e.stopPropagation();
            var mediaId = $(this).data('id');
            deleteSingleMedia(mediaId);
        });
        $(document).on('click', '.media-card .btn-rename', function(e) {
            e.stopPropagation();
            var mediaId = $(this).data('id');
            renameMedia(mediaId);
        });
    }

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    // 加载文件夹列表
    function loadFolders() {
        window.app.get('/medias/folders').then((res) => {
            if(res.code == 0){
                app.reloadById('folder-panel', res.data);
                $(`.folder-item[data-id="${currentFolderId}"]`).addClass('active');
            }
        })
    }

    // 加载素材列表
    function loadMedias() {
        var params = {
            p: currentPage,
            size: pageSize
        };

        if (currentFolderId) {
            params.folder_id = currentFolderId;
        }

        if (currentKeyword) {
            params.keyword = currentKeyword;
        }

        window.app.get('/medias', params).then(function(res) {
            var list = res.data || [];
            var total = res.total || 0;
            var totalPages = Math.ceil(total / res.size);
            var isEmpty = !total

            // 格式化素材数据
            var formattedMedias = list.map(function(media) {
                return {
                    id: media.id,
                    title: media.title || '未命名',
                    media_type: media.media_type,
                    media_type_name: media.media_type_name || media.media_type,
                    thumbnail: withAuth(media.cover_url || media.file_url),
                    size: formatFileSize(media.file_size),
                    createdAt: media.created_at ? new Date(media.created_at).toLocaleDateString('zh-CN') : ''
                };
            });

            // 构建分页数据
            var paginationData = null;
            if (totalPages > 1) {
                var pages = [];
                for (var i = 1; i <= totalPages; i++) {
                    pages.push(i);
                }
                paginationData = {
                    p: currentPage,
                    totalPages: totalPages,
                    total: total,
                    pages: pages
                };
            }

            // 刷新组件
            app.reloadById('medias-grid', { medias: formattedMedias, isEmpty:isEmpty });
            app.reloadById('texts-pagination', { data: paginationData });

        }).catch(function(error) {
            console.error('加载素材失败:', error);
            app.reloadById('medias-grid', { medias: [] });
        });
    }
    // 跳转页面
    function goToPage(page) {
        currentPage = page;
        loadMedias();
    }

    // 显示上传模态框
    function showUploadModal() {
        clearFileList();
        $('#upload-modal').addClass('show');
    }

    function hideUploadModal() {
        $('#upload-modal').removeClass('show');
    }

    function handleDrop(e) {
        var files = e.originalEvent.dataTransfer.files;
        addFiles(files);
    }

    function handleFileSelect(e) {
        var files = e.target.files;
        addFiles(files);
        e.target.value = '';
    }

    function addFiles(files) {
        for (var i = 0; i < files.length; i++) {
            var file = files[i];
            var exists = selectedFiles.some(function(f) { return f.name === file.name && f.size === file.size; });
            if (!exists) {
                selectedFiles.push(file);
            }
        }
        renderFileList();
    }

    function renderFileList() {
        var container = $('#file-list');
        var listContainer = $('#file-list-container');
        var uploadActions = $('#upload-actions');
        var fileCount = $('#file-count');

        if (selectedFiles.length === 0) {
            listContainer.hide();
            uploadActions.hide();
            return;
        }

        listContainer.show();
        uploadActions.show();
        fileCount.text(selectedFiles.length);

        var html = '';
        selectedFiles.forEach(function(file, index) {
            var icon = getFileIcon(file.type);
            var size = formatFileSize(file.size);
            var colorStyle = file.type.startsWith('image/') ? 'background: rgba(126, 34, 206, 0.1); color: #7e22ce;' :
                             file.type.startsWith('video/') ? 'background: rgba(30, 58, 138, 0.1); color: #1e3a8a;' :
                             file.type.startsWith('audio/') ? 'background: rgba(4, 120, 87, 0.1); color: #047857;' :
                             'background: #f6f6f3; color: #62625b;';

            html += '<div class="file-item">' +
                    '<div class="file-item-icon" style="' + colorStyle + '"><i class="' + icon + '"></i></div>' +
                    '<div class="file-item-info">' +
                    '<div class="file-item-name">' + file.name + '</div>' +
                    '<div class="file-item-size">' + size + '</div></div>' +
                    '<button class="file-item-remove" onclick="removeFile(' + index + ')"><i class="ri-close-line"></i></button>' +
                    '</div>';
        });

        container.html(html);
    }

    window.removeFile = function(index) {
        selectedFiles.splice(index, 1);
        renderFileList();
    };

    function clearFileList() {
        selectedFiles = [];
        renderFileList();
        $('#upload-progress').hide().html('');
    }

    function getFileIcon(mimeType) {
        if (mimeType.startsWith('image/')) return 'ri-image-line';
        if (mimeType.startsWith('video/')) return 'ri-video-line';
        if (mimeType.startsWith('audio/')) return 'ri-music-line';
        return 'ri-file-line';
    }

    function formatFileSize(bytes) {
        if (!bytes || bytes === 0) return '0 B';
        var k = 1024;
        var sizes = ['B', 'KB', 'MB', 'GB'];
        var i = Math.floor(Math.log(bytes) / Math.log(k));
        return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
    }

    async function startUpload() {
        if (selectedFiles.length === 0) {
            window.app.ui.error('请先选择要上传的文件');
            return;
        }

        var uploadProgress = $('#upload-progress');
        var uploadActions = $('#upload-actions');
        var fileListContainer = $('#file-list-container');

        uploadProgress.show();
        uploadActions.hide();
        fileListContainer.hide();

        var successCount = 0;
        var failCount = 0;

        for (var i = 0; i < selectedFiles.length; i++) {
            var file = selectedFiles[i];
            var fileId = 'file-' + i;

            uploadProgress.append(
                '<div class="upload-progress-item uploading" id="' + fileId + '">' +
                '<div class="upload-progress-icon"><i class="ri-loader-4-line" style="animation: spin 1s linear infinite;"></i></div>' +
                '<div class="upload-progress-info">' +
                '<div class="upload-progress-name">' + file.name + '</div>' +
                '<div class="upload-progress-status">上传中...</div></div></div>'
            );

            try {
                await uploadSingleFile(file);
                successCount++;
                $('#' + fileId).removeClass('uploading').addClass('success')
                    .find('.upload-progress-icon').html('<i class="ri-check-line"></i>')
                    .end().find('.upload-progress-status').text('上传成功');
            } catch (error) {
                failCount++;
                $('#' + fileId).removeClass('uploading').addClass('failed')
                    .find('.upload-progress-icon').html('<i class="ri-close-line"></i>')
                    .end().find('.upload-progress-status').text(error.message || '上传失败');
            }
        }

        uploadProgress.append(
            '<div style="margin-top: 16px; padding: 16px; background: #f6f6f3; border-radius: 12px;">' +
            '<p style="font-weight: 600; margin-bottom: 4px;">上传完成</p>' +
            '<p style="font-size: 14px; color: #62625b;">成功: ' + successCount + ' 个，失败: ' + failCount + ' 个</p></div>'
        );

        loadMedias();
        loadFolders();

        setTimeout(function() {
            hideUploadModal();
            clearFileList();
        }, 2000);
    }

    async function uploadSingleFile(file) {
        var mediaType = 'file';
        if (file.type.startsWith('image/')) mediaType = 'image';
        else if (file.type.startsWith('video/')) mediaType = 'video';
        else if (file.type.startsWith('audio/')) mediaType = 'audio';

        var formData = new FormData();
        formData.append('file', file);
        formData.append('media_type', mediaType);
        if (currentFolderId) {
            formData.append('folder_id', currentFolderId.toString());
        }

        // 使用 app.post 上传 FormData (路径不带 /medias 前缀，app.post 会自动加上 /api/medias)
        var result = await window.app.post('/medias/upload', formData);

        return result;
    }

    // 创建文件夹
    function showCreateFolderModal() {
        $('#create-folder-modal').addClass('show');
        $('#folder-name-input').val('').focus();
    }

    function hideCreateFolderModal() {
        $('#create-folder-modal').removeClass('show');
    }

    async function createFolder() {
        var name = $('#folder-name-input').val().trim();
        if (!name) {
            window.app.ui.error('请输入文件夹名称');
            return;
        }

        try {
            await window.app.post('/medias/folders', { name: name });
            loadFolders();
            hideCreateFolderModal();
        } catch (error) {
            console.error('创建文件夹失败:', error);
            window.app.ui.error('创建文件夹失败: ' + error.message);
        }
    }

    // 预览素材
    async function previewMedia(mediaId) {
        try {
            var res = await window.app.get('/medias/' + mediaId);
            var media = res.data;

            if (!media) {
                console.error('未找到素材数据');
                return;
            }

            var previewHtml = '';
            var fileUrl = withAuth(media.file_url || media.oss_url);

            switch (media.media_type) {
                case 'image':
                    // 图片不预览，只显示信息
                    previewHtml = '<img src="' + fileUrl + '" style="max-width: 100%; max-height: 70vh; border-radius: 12px;">' +
                        '<h3 style="font-size: 18px; font-weight: 700; margin-top: 16px;">' + media.title + '</h3>' +
                        '<p style="font-size: 14px; color: #62625b;">' + formatFileSize(media.file_size) + '</p>' +
                        '<a href="' + fileUrl + '" target="_blank" style="display: inline-block; margin-top: 16px; padding: 10px 20px; background: #e60023; color: white; border-radius: 12px; text-decoration: none;">在新窗口打开</a>';
                    break;
                case 'video':
                    previewHtml = '<video controls autoplay style="width: 100%; max-height: 70vh; border-radius: 12px;">' +
                        '<source src="' + fileUrl + '" type="' + media.mime_type + '" /></video>' +
                        '<div style="margin-top: 16px;"><h3 style="font-size: 18px; font-weight: 700;">' + media.title + '</h3>' +
                        '<p style="font-size: 14px; color: #62625b;">' + formatFileSize(media.file_size) + '</p></div>';
                    break;
                case 'audio':
                    previewHtml = '<div style="width: 120px; height: 120px; background: linear-gradient(135deg, #047857, #10b981); border-radius: 50%; display: flex; align-items: center; justify-content: center; margin: 0 auto 20px;">' +
                        '<i class="ri-music-line" style="font-size: 60px; color: white;"></i></div>' +
                        '<h3 style="font-size: 18px; font-weight: 700; margin-bottom: 8px;">' + media.title + '</h3>' +
                        '<p style="font-size: 14px; color: #62625b; margin-bottom: 16px;">' + formatFileSize(media.file_size) + '</p>' +
                        '<audio controls autoplay style="width: 100%;"><source src="' + fileUrl + '" type="' + media.mime_type + '" /></audio>';
                    break;
                default:
                    previewHtml = '<i class="ri-file-line" style="font-size: 80px; color: #91918c;"></i>' +
                        '<h3 style="font-size: 18px; font-weight: 700; margin-top: 16px;">' + media.title + '</h3>' +
                        '<p style="font-size: 14px; color: #62625b;">' + formatFileSize(media.file_size) + '</p>';
            }

            $('#preview-container').html(previewHtml);
            $('#preview-modal').addClass('show');
        } catch (error) {
            console.error('预览素材失败:', error);
        }
    }

    function closePreview() {
        $('#preview-modal').removeClass('show');
        $('#preview-container').find('video,audio').each(function() {
            this.pause();
            this.currentTime = 0;
        });
    }

    // 删除文件夹
    async function deleteFolder(folderId) {
        const ok = await AppManager.confirm({ title: '删除文件夹', content: '确定要删除这个文件夹吗？文件夹内的素材将移动到根目录。' });
        if (!ok) return;
        window.app.delete('/medias/folders/' + folderId).then(function(res) {
            if (res.code === 0) {
                loadFolders();
                loadMedias();
            } else {
                window.app.ui.error(res.msg || '删除失败');
            }
        });
    }

    // 移动素材到文件夹
    function moveMediaToFolder(mediaId, folderId) {
        window.app.put('/medias/' + mediaId, { folder_id: folderId }).then(function(res) {
            if (res.code === 0) {
                loadMedias();
                loadFolders();
            } else {
                window.app.ui.error(res.msg || '移动失败');
            }
        });
    }

    // 删除单个素材
    async function deleteSingleMedia(mediaId) {
        const ok = await AppManager.confirm({ title: '删除素材', content: '确定要删除这个素材吗？' });
        if (!ok) return;
        window.app.delete('/medias/' + mediaId).then(function(res) {
            if (res.code === 0) {
                loadMedias();
                loadFolders();
            } else {
                window.app.ui.error(res.msg || '删除失败');
            }
        });
    }

    // 重命名素材
    function renameMedia(mediaId) {
        var newName = prompt('请输入新名称：');
        if (!newName || !newName.trim()) {
            return;
        }
        window.app.put('/medias/' + mediaId, { title: newName.trim() }).then(function(res) {
            if (res.code === 0) {
                loadMedias();
            } else {
                window.app.ui.error(res.msg || '重命名失败');
            }
        });
    }
    // 导出全局函数
    window.removeFile = window.removeFile;

    // 启动
    init();
});
