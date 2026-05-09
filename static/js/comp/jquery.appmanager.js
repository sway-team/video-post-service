'use strict';

class DialogManager {
    static dialogs = new Map()
    // 统一的对话框模板
    static _template(options) {
        const { id, title, content, widthCss, buttons } = options;
        return `
            <div id="${id}" style="position:fixed;top:0;left:0;right:0;bottom:0;background:rgba(0,0,0,0.5);display:flex;align-items:center;justify-content:center;z-index:9999;">
                <div style="${widthCss}margin:0 32px;background:var(--box-bg, #fff);border:1px solid var(--border-color, #e5e5e0);border-radius:16px;padding:24px;box-shadow:0 20px 25px -5px rgba(0,0,0,0.1);max-height:90vh;overflow-y:auto;width:100%;">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;">
                        <h3 style="font-size:18px;font-weight:600;color:var(--box-text, #211922);">${title}</h3>
                    </div>
                    <div element="content" style="margin-bottom:24px;">${content}</div>
                    <div style="display:flex;justify-content:flex-end;gap:12px;">
                        ${buttons}
                    </div>
                </div>
            </div>
        `;
    }

    // 统一的按钮模板
    static _buttonTemplate(type, text, className = '') {
        const baseStyle = 'padding:8px 16px;border-radius:12px;border:none;font-size:14px;font-weight:500;cursor:pointer;outline:none;';
        const typeStyles = {
            cancel: 'background:#e5e5e0;color:#211922;',
            confirm: 'background:#e60023;color:#ffffff;',
            primary: 'background:#3b82f6;color:#ffffff;'
        };
        
        return `<button data-action="${type}" style="${baseStyle}${typeStyles[type]}">${text}</button>`;
    }

    // 核心创建方法
    static _create(type, options) {
        const defaults = {
            id: `app_${type}_${Math.random().toString(36).substr(2, 9)}`,
            title: '提示',
            content: '',
            contentNode: null,
            widthCss: 'max-width:512px;',
            confirmText: '确定',
            cancelText: '取消',
            onShow: null,
            onClose: null,
            onConfirm: null,
            onCancel: null
        };

        const config = { ...defaults, ...options };
        
        // 根据类型生成按钮
        let buttons = '';
        if (type === 'modal') {
            if(config.cancelText){
                buttons += DialogManager._buttonTemplate('cancel', config.cancelText);
            }
            if(config.confirmText){
                buttons += DialogManager._buttonTemplate('confirm', config.confirmText);
            }

        } else if (type === 'confirm') {
            buttons = DialogManager._buttonTemplate('cancel', config.cancelText || '取消') + 
                     DialogManager._buttonTemplate('confirm', config.confirmText || '确定');
        } else if (type === 'alert') {
            buttons = DialogManager._buttonTemplate('confirm', config.confirmText || '确定');
        }

        const html = DialogManager._template({ ...config, buttons });
        const dialog = $(html);

        if(config.contentNode){
            dialog.find('[element="content"]').append(config.contentNode.show())
        }
        
        $('body').append(dialog);
        
        // 存储对话框信息
        DialogManager.dialogs.set(config.id, {
            element: dialog,
            options: config,
            type: type
        });

        // 绑定事件并返回Promise
        return DialogManager._bindEvents(dialog, config, type);
    }

    // 统一的事件绑定
    static _bindEvents(dialog, config, type) {

        return new Promise((resolve) => {
            // 取消按钮
            dialog.find('button[data-action="cancel"]').on('click', () => {
                if (config.onCancel) config.onCancel(dialog);
                resolve(type === 'modal' ? { action: 'cancel', dialog } : false);
                DialogManager.closeDialog(config.id);
            });

            // 确认按钮
            dialog.find('button[data-action="confirm"]').on('click', () => {
                if (config.onConfirm) {
                   var isOk = config.onConfirm(dialog);
                   if(isOk === false){
                       return
                   }
                }
                resolve(type === 'modal' ? { action: 'confirm', dialog } : true);
                DialogManager.closeDialog(config.id);
            });

            // 显示回调
            if (config.onShow) config.onShow(dialog);
        });
    }

    // 公共API方法
    static modal(options) {
        return DialogManager._create('modal', options);
    }

    static confirm(options) {
        if (typeof options === 'string') {
            options = { content: options };
        }
        
        const defaults = {
            title: '确认',
            content: '确定要执行此操作吗？'
        };
        
        return DialogManager._create('confirm', { ...defaults, ...options });
    }

    static alert(message, options = {}) {
        const config = {
            title: '提示',
            content: message,
            ...options
        };
        
        return DialogManager._create('alert', config);
    }
    
    static tip(message, options = {}) {
        if(typeof(options) == 'string'){
            options = { type: options };
        }
        const config = {
            type: 'info',
            duration: 3000,
            position: 'top',
            offset: 30,
            showIcon: true,
            ...options
        };

        const tipId = `tip-${Date.now()}-${Math.random().toString(36).substr(2, 5)}`;
        
        // 类型配置
        const typeConfig = {
            success: { 
                bg: 'linear-gradient(135deg, #10b981, #059669)', 
                icon: '✓', 
                color: '#ffffff' 
            },
            warning: { 
                bg: 'linear-gradient(135deg, #f59e0b, #d97706)', 
                icon: '⚠', 
                color: '#ffffff' 
            },
            error: { 
                bg: 'linear-gradient(135deg, #ef4444, #dc2626)', 
                icon: '✕', 
                color: '#ffffff' 
            },
            info: { 
                bg: 'linear-gradient(135deg, #3b82f6, #2563eb)', 
                icon: 'ℹ', 
                color: '#ffffff' 
            }
        };

        const theme = typeConfig[config.type] || typeConfig.info;
        
        // 创建提示元素
        const $tip = $(`
            <div id="${tipId}" style="display:flex;align-items:center;gap:8px;">
                ${config.showIcon ? `<span style="font-size:16px;font-weight:bold;">${theme.icon}</span>` : ''}
                <span style="flex:1;line-height:1.4;">${message}</span>
            </div>
        `);

        // 设置样式
        $tip.css({
            position: 'fixed',
            zIndex: 9999,
            background: theme.bg,
            color: theme.color,
            padding: '12px 20px',
            borderRadius: '12px',
            boxShadow: '0 10px 25px rgba(0, 0, 0, 0.15), 0 4px 10px rgba(0, 0, 0, 0.1)',
            minWidth: '200px',
            maxWidth: '400px',
            fontSize: '14px',
            fontWeight: '500',
            backdropFilter: 'blur(10px)',
            border: '1px solid rgba(255, 255, 255, 0.2)',
            opacity: 0,
            transform: DialogManager._getTipInitialTransform(config.position),
            transition: 'all 0.4s cubic-bezier(0.68, -0.55, 0.265, 1.55)',
            pointerEvents: 'none'
        });

        // 设置位置
        DialogManager._setTipPosition($tip, config);
        
        // 添加到页面
        $('body').append($tip);
        
        // 显示动画
        requestAnimationFrame(() => {
            $tip.css({
                opacity: 1,
                transform: DialogManager._getTipFinalTransform(config.position)
            });
        });

        // 自动关闭
        if (config.duration > 0) {
            setTimeout(() => {
                $tip.css({
                    opacity: 0,
                    transform: DialogManager._getTipHideTransform(config.position)
                });
                
                setTimeout(() => $tip.remove(), 400);
            }, config.duration);
        }

        return tipId;
    }

    // 辅助方法：获取初始变换
    static _getTipInitialTransform(position) {
        const transforms = {
            top: 'translateX(-50%) translateY(-100%)',
            bottom: 'translateX(-50%) translateY(100%)',
            center: 'translate(-50%, -50%) scale(0.8)',
            'top-left': 'translateX(-100%) translateY(-100%)',
            'top-right': 'translateX(100%) translateY(-100%)',
            'bottom-left': 'translateX(-100%) translateY(100%)',
            'bottom-right': 'translateX(100%) translateY(100%)'
        };
        return transforms[position] || transforms.top;
    }

    // 辅助方法：获取最终变换
    static _getTipFinalTransform(position) {
        const transforms = {
            top: 'translateX(-50%) translateY(0)',
            bottom: 'translateX(-50%) translateY(0)',
            center: 'translate(-50%, -50%) scale(1)',
            'top-left': 'translateX(0) translateY(0)',
            'top-right': 'translateX(0) translateY(0)',
            'bottom-left': 'translateX(0) translateY(0)',
            'bottom-right': 'translateX(0) translateY(0)'
        };
        return transforms[position] || transforms.top;
    }

    // 辅助方法：获取隐藏变换
    static _getTipHideTransform(position) {
        const transforms = {
            top: 'translateX(-50%) translateY(-100%)',
            bottom: 'translateX(-50%) translateY(100%)',
            center: 'translate(-50%, -50%) scale(0.8)',
            'top-left': 'translateX(-100%) translateY(-100%)',
            'top-right': 'translateX(100%) translateY(-100%)',
            'bottom-left': 'translateX(-100%) translateY(100%)',
            'bottom-right': 'translateX(100%) translateY(100%)'
        };
        return transforms[position] || transforms.top;
    }

    // 辅助方法：设置位置
    static _setTipPosition($tip, config) {
        const positions = {
            top: { top: config.offset, left: '50%' },
            bottom: { bottom: config.offset, left: '50%' },
            center: { top: '50%', left: '50%' },
            'top-left': { top: config.offset, left: config.offset },
            'top-right': { top: config.offset, right: config.offset },
            'bottom-left': { bottom: config.offset, left: config.offset },
            'bottom-right': { bottom: config.offset, right: config.offset }
        };
        
        const pos = positions[config.position] || positions.top;
        $tip.css(pos);
    }

    static closeDialog(id) {
        const dialogInfo = DialogManager.dialogs.get(id);
        if (!dialogInfo) return false;

        const { element, options } = dialogInfo;
        
        if (options?.onClose) options.onClose(element);
        
        element.find('button').off('click');
        element.hide();
        if(options.contentNode){
            options.contentNode.hide()
            $('body').append(options.contentNode)
        }
        
        setTimeout(() => {
            element.remove();
            DialogManager.dialogs.delete(id);
        }, 300);

        return true;
    }

    static closeDialogAll(type = null) {
        const idsToClose = Array.from(DialogManager.dialogs.entries())
            .filter(([_, info]) => !type || info.type === type)
            .map(([id]) => id);
        
        idsToClose.forEach(id => DialogManager.closeDialog(id));
    }
}

class FormManager {
    constructor(){}

    static getFormData(parent, isChange, notEmpty) {
        var ret = {};
        var elList = parent.find('[name]');
        var cacheItem = parent.data('cache');
        var formItem = {};
        var checkedNames = [];
        var radioNames = [];

        $.each(elList, function(i, el){
            el = $(el);
            var value = el.val();
            var name = el.attr('name');
            var type = el.attr('type');
            if(type == 'checkbox'){
                checkedNames.push(name);
                return;
            }else if(type == 'radio'){
                radioNames.push(name);
                return;
            }
            
            formItem[name] = value;

            if(isChange && cacheItem){
                if(cacheItem[name] != value){
                    ret[name] = value;
                }
            }else if(notEmpty){
                if(value != ''){
                    ret[name] = value;
                }              
            }else{
                ret[name] = value;
            }
        });


        if(radioNames.length){
            radioNames = $.unique(radioNames)
            $.each(radioNames, function(i, name){
                ret[name] = parent.find('[name="'+name+'"]:checked').val();
            });
        }

        if(checkedNames.length){
            checkedNames = $.unique(checkedNames)
            $.each(checkedNames, function(i, name){
                parent.find('[name="'+name+'"]:checked').each(function(index, input){
                    input = $(input);
                    var val = input.val();
                    if(!ret[name]){
                        ret[name] = [];
                    }
                    ret[name].push(val);
                });
            });
        }

        if(!$.isEmptyObject(ret)){
            if(formItem['id']){
                ret['id'] = formItem['id'];  
            }
        }

        return ret;
    };

    static setFormData(parent, item, letChange) {
        var elList = parent.find('[name]');
        var formItem = {};

        $.each(elList, function(i, el){
            el = $(el);
            var val = el.val();
            var name = el.attr('name');
            formItem[name] = val;
        }); 

        if(!item || $.isArray(item)){
            parent.data('cache',formItem);
            return false;
        }

        $.each(elList, function(i, el){
            el = $(el);
            var name = el.attr('name');
            var type = el.attr('type');

            if(type == 'radio'){
                return;
            }

            if(typeof item == 'string'){
                el.val(item);
            }else if(item[name] !== undefined){
                el.val(item[name]);
            }

            if(type == 'textarea' || type == 'select'){
                el.trigger('change');
            }
            
            formItem[name] = el.val();
        });
        
        !letChange && parent.data('cache',formItem);
    };

    static disabled(parent, disList, able) {
        var elList = parent.find('[name]');
        $.each(elList, function(i, el){
            if($.inArray($(el).attr('name'), disList) != -1){
                if(able){
                    $(el).attr('disabled', 'disabled')
                }else{
                    $(el).removeAttr('disabled');
                }
            }
        });
    };

    static emptyFormData(parent) {
        var elList = parent.find('[name]');
        var item = {};
        $.each(elList, function(i, el){
            el = $(el);
            var type = el.attr('type');
            if(type == 'radio' || type == 'checkbox'){
                return
            }else{
                el.val("");
            }
            item[el.attr('name')] = "";
            if(type == 'textarea'){
                el.trigger('change');
            }
        });
        console.log(item);
        parent.data('cache',item);
    };
    
    
}

class NetManager {
    constructor(){}
    static getUrlParam(paramName) {
        const urlParams = new URLSearchParams(window.location.search);
        return urlParams.get(paramName);
    }
    static async get(url, data, headers) {
        if(data){
            url += '?' + $.param(data)
        }
        const ret = await fetch(url, {
            method: 'GET',
            headers: Object.assign({
                'Content-Type': 'application/json',
            }, headers),
        })
        .then(response => {
            if(response.ok){
                return response.json()
            }else{
                return {code:-1, msg:'网络错误:'+response.status+':'+response.statusText}
            }
        })
        return ret
    }
    static async post(url, data, headers) {
        var method =  'POST'
        if(headers?.method){
          method = headers.method
          delete headers.method
        }
        
        var fetchOptions = {
            method: method,
            body: data
        };

        
        if(data instanceof FormData){
            // FormData 不设置 Content-Type，让浏览器自动设置 multipart/form-data
            fetchOptions.headers = headers || {};
        } else {
            fetchOptions.body = JSON.stringify(data)
            fetchOptions.headers = Object.assign({
                'Content-Type': 'application/json',
            }, headers || {})
        }
      
        const ret = await fetch(url, fetchOptions)
        .then(response => {
            if(response.ok){
                return response.json()
            }else{
                return {code:-1, msg:'网络错误:'+response.status+':'+response.statusText}
            }
        })
        return ret
    }
    static async delete(url, headers) {
        headers = Object.assign({
            'Content-Type': 'application/json',
        }, headers)
        const ret = await fetch(url, {
            method: 'DELETE',
            headers: headers
        })
        .then(response => {
            if(response.ok){
                return response.json()
            }else{
                return {code:-1, msg:'网络错误:'+response.status+':'+response.statusText}
            }
        })
        return ret
    }
}

class Timer {
    constructor(){}
    static countdown(seconds, onProgress, onComplete) {
        let remainingTime = seconds;
        
        // 立即执行一次回调，显示初始状态
        if (typeof onProgress === 'function') {
            onProgress(remainingTime);
        }
        
        const timer = setInterval(() => {
            remainingTime--;
            
            if (remainingTime <= 0) {
                clearInterval(timer);
                if (typeof onComplete === 'function') {
                    onComplete();
                }
            } else if (typeof onProgress === 'function') {
                onProgress(remainingTime);
            }
        }, 1000);

        return timer;
    }
    static format(date, format='MM月dd日') {
        if(!date){
            return ''
        }
        if(typeof(date) == 'string' || typeof(date) == 'number'){
            date = new Date(date);
        }
        if(!(date instanceof Date)){
            return false;
        }

        if(format == 'relative'){
            // 增加几天前，几小时前，几分钟前
            const now = new Date();
            const diff = now.getTime() - date.getTime();
            const diffDays = Math.floor(diff / (1000 * 60 * 60 * 24));
            const diffHours = Math.floor(diff / (1000 * 60 * 60));
            const diffMinutes = Math.floor(diff / (1000 * 60));
            const diffSeconds = Math.floor(diff / 1000);
            
            if(diffDays < 7){
                if(diffDays > 0){
                    return diffDays + '天前';
                }else if(diffHours > 0){
                    return diffHours + '小时前';
                }else if(diffMinutes > 0){
                    return diffMinutes + '分钟前';
                }else{
                    return '刚刚';
                }
            }else{
                return Timer.format(date, 'MM月dd日');
            }            
        }


        const o = {
            'M+': date.getMonth() + 1,
            'd+': date.getDate(),
            'h+': date.getHours(),
            'm+': date.getMinutes(),
            's+': date.getSeconds(),
            'q+': Math.floor((date.getMonth() + 3) / 3),
            'S': date.getMilliseconds()
        };
        // 增加中文月份
        // const months = ['一月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '十一月', '十二月'];
        // if (/(M+)/.test(format)) {
        //     format = format.replace(RegExp.$1, (RegExp.$1.length === 1) ? (date.getMonth() + 1) : months[date.getMonth()]);
        // }
        if (/(y+)/.test(format)) {
            format = format.replace(RegExp.$1, (date.getFullYear() + '').substr(4 - RegExp.$1.length));
        }
        for (const k in o) {
            if (new RegExp('(' + k + ')').test(format)) {
                format = format.replace(RegExp.$1, RegExp.$1.length === 1 ? o[k] : ('00' + o[k]).substr(('' + o[k]).length));
            }
        }
        return format;
    }
}

class AppElement {

    element = new Map
    constructor(app, root, conf={}) {
        
        this.app = app
        this.root = root
        this.conf = conf
        if (conf.theme) {
            this.root.addClass(conf.theme)
        }
        this.data = conf.data;

        if(this.conf.uninit){
            return;
        }
        
        this.init();

        if(this.conf.net == true){
            this.loadData();    
        }
    }

    setConf(conf){
        this.conf = {...this.conf, ...conf}
    }

    setContent(obj){
        if(!obj){
            return;
        }
        for(const key in obj){
            var el = this.element.get(key)
            el && el.text(obj[key])
        }
    }

    scan(){
        const that = this 
        that.root.find('[element]').each(function(){
            const node = $(this)
            const elementId = node.attr('element')
            that.element.set(elementId, node)
            node.removeAttr('element')
        })
    }

    async reload(conf){
        this.conf = {...this.conf, ...conf};
        // this.root.empty()
        await this.loadData();
    }

    async loadData(param, elementQuery, func=null) {

        const dataSource = this.conf.url;
        
        if(!dataSource){
            console.error('未配置数据源');
            return
        }

        if (this.loading) return;
        this.loading = true;

        if(this.conf.mix){
            this.app.mixObjAttr(this.conf);
        }

        if(!param){
            param = this.conf.param
        }else{
            param = {...this.conf.param, ...param}
        }

        var response = {}

        try {
            // 从配置中获取数据源
            response = await this.app.get(dataSource, param);
            console.log('网络请求成功:', dataSource);
            func && func(response)

            if(this.conf.handler){
                response = this.app.handler(this.conf.handler, response)
            }

            this.render(response, elementQuery);
            this.app.setData(this.conf.initData, 'data', response.data)
            this.conf.data = response.data
        } catch (error) {
            console.error('网络请求错误:', error);
        } finally {
            this.loading = false;
            this.app.trigger(this.conf.id + ':loadData', response)
            this.app.trigger(this.conf.initData, response)
            return Promise.resolve(response)
        }
    }

    render(res, elementQuery) {
        const that = this

        if (res.code != 0) {
            console.error('加载数据失败:', res.msg);
            return
        }


        if(!elementQuery && this.conf.elementQuery){
            elementQuery = this.conf.elementQuery
        }

        if(elementQuery == 'norender'){
            return
        }

        if(res.p){
            that.conf.param.p = Number(res.p)
        }
        // if(res.total == 0){
        //     that.app.trigger(that.conf.id + ':loadData', res)
        //     return
        // }

        var confData = $.extend({}, that.conf, res)        
        var html = that.app.template(that.conf.element, confData);
        var contentEl = $(html)
        var box = that.root
        if(elementQuery){
            contentEl = contentEl.find(elementQuery)
            box.find(elementQuery).replaceWith(contentEl)
        }else if(res.p > 1){
            box = that.root.children().last()
            box.append(contentEl.children())
        }else{
            if(that.conf.itemCss){
                contentEl.addClass(that.conf.itemCss)
            }

            box.empty()
            if(contentEl.length == 1){
                contentEl = contentEl.children()                    
            }
            box.append(contentEl)
        }
        that.scan()
        that.app.scan()
    }
    // 工具方法
    tip(message, type = 'info', position = 'top-right') {
        AppManager.tip(message, { 'position': position, 'type': type });
    }

    stip(message) {
        this.tip(message, 'success');
    }

    etip(message) {
        this.tip(message, 'error');
    }

    async init() {}
}



class AppManager{
    constructor(root, conf) {
        this.root = $(root);
        this.conf = $.extend({}, AppManager.defaults, conf);
        this.inited = false;
        this.firstScan = true;
        this.init()
        this.bindEvent()
        AppManager.apps.push(this)
        
        // 将静态方法绑定到实例上，方便使用
        this.confirm = DialogManager.confirm.bind(DialogManager);
        this.alert = DialogManager.alert.bind(DialogManager);
        this.tip = DialogManager.tip.bind(DialogManager);
        this.closeDialog = DialogManager.closeDialog.bind(DialogManager);
        this.closeDialogAll = DialogManager.closeDialogAll.bind(DialogManager);
    }

    static elementClass = new Map
    static actionClass = new Map
    static apps = []

    static registerElement(name, elementClass) {
        console.log('registerElement', name)
        if (AppManager.elementClass.get(name)) {
            console.error(`${name} 组件已注册`)
            return false;
        }
        this.elementClass.set(name, elementClass);
    }

    static registerAction(name, func) {
        console.log('registerAction', name)
        if (AppManager.actionClass.get(name)) {
            console.error(`${name} 行为已注册`)
            return false;
        }
        this.actionClass.set(name, func);
    }

    element = new Map
    elementData = new Map
    instance = new Map
    checkTemplateLoaded = new Map


    event(event, func){
        $(this).on('event:' + event, func);
    }
    offevent(event, func){
        $(this).off('event:' + event, func);
    }

    trigger(event, args){
        // console.log('app-trigger: event:'+event, args)
        $(this).trigger('event:'+event, args);
    }

    bindEvent(){
        const that = this;
        const func = function(e){
            var node = $(this)
            var event = node.attr('event')
            if(!event){
                return
            }
            $(that).trigger('event:'+event, [e, node])
            return true;
        };
        $(that.root).on('click', 'a[event], button[event]', func);
        $(that.root).on('change', 'select[event]', func);
        $(that.root).on('change', 'input[event]', func);

    }

    bindAction(name, that){
        const func = AppManager.actionClass.get(name)
        if(!func){
            return false
        }
        return func.bind(that)
    }


    init() {
        this.setTheme()
        // 从本地存储获取 token
        const token = localStorage.getItem('userToken');
        if (token) {
            this.userToken = token;
            console.log('getUserToken', token)
        }

    }

    setUserToken(token) {
        console.log('setUserToken', token)
        if (token) {
            // 保存到实例和本地存储
            this.userToken = token;
            localStorage.setItem('userToken', token);
        } else {
            // 如果 token 为空，清除存储
            this.userToken = null;
            localStorage.removeItem('userToken');
        }
    }

    async get(path, data){
        const that = this
        if(path && path.indexOf('http') == -1 && this.conf.netHost){
            path = this.conf.netHost + path
        }
        var headers = {}
        if(this.userToken){
            headers = {
                'Authorization': 'Bearer ' + this.userToken
            }
        }
        const res = await NetManager.get(path, data, headers)
        // 统一错误处理
        if(res.code != 0){
            AppManager.alert(res.msg)
        }
        return res
    }

    async post(path, data, conf={}){
        conf.method = 'POST'
        return this._sendRequest(path, data, conf)
    }

    async put(path, data, conf={}){
        conf.method = 'PUT'
        return this._sendRequest(path, data, conf)
    }

    async _sendRequest(path, data, conf={}){
        const that = this
        that.loading(true)  
        if(path && path.indexOf('http') == -1 && this.conf.netHost){
            path = this.conf.netHost + path
        }
        var headers = {}
        if(this.userToken){
            headers['Authorization'] = `Bearer ${this.userToken}`
        }
        if(conf.method){
          headers['method'] = conf.method
        }
        return await NetManager.post(path, data, headers).then(res=>{
            that.loading(false)
            if(res.code != 0 && !conf.not_err_alert){
                AppManager.alert(res.msg)
            }
            return res
        }).catch((e) => {
            that.loading(false)
            AppManager.alert('请求失败，请稍后重试')
            return e
        })
    }

    // DELETE 请求
    async delete(path, conf={}) {
        const that = this
        that.loading(true)  
        if(path && path.indexOf('http') == -1 && this.conf.netHost){
            path = this.conf.netHost + path
        }
        var headers = {}
        if(this.userToken){
            headers['Authorization'] = `Bearer ${this.userToken}`
        }
        return await NetManager.delete(path, headers).then(res=>{
            that.loading(false)
            if(res.code != 0 && !conf.not_err_alert){
                AppManager.alert(res.msg)
            }
            return res
        }).catch((e) => {
            that.loading(false)
            AppManager.alert('请求失败，请稍后重试')
            return e
        })
    }
    
    // 处理token过期
    handleTokenExpired(res){
        this.setUserToken(null)  // 清除token
        AppManager.tip('登录已过期，请重新登录', 'warning')
        
        setTimeout(() => {
            var url = '/'
            if(res.redirect){
              url = res.redirect
            }else if(this.conf.checkTokenUrl){
              url = this.conf.checkTokenUrl                    
            }
            location.href = url 
        }, 1500)
    }
    modal(conf){
        var that = this
        if(conf.templateId){
            return that.loadTemplate([conf.templateId], conf.templatePath || '').then(()=>{
                conf.content = that.template(conf.templateId, conf)
                return DialogManager.modal(conf)
            })
        }
        
        return DialogManager.modal(conf)
    }

    mixObjAttr(mixObj){
        var mixList = mixObj.mix;
        var config = this.conf;
        var pageInfo = config.data['page:info'];
        var auth = pageInfo['user'];
        $.each(mixList, function(key2, item2){
            var itemObj = mixObj;

            if(item2.dir == 'param'){
                itemObj = mixObj.param;
            }

            var field = item2.field;

            if(item2.func == 'auth_id'){
                itemObj[field] = auth.id;
            }else if(item2.func == 'page_info'){
                itemObj[field] = pageInfo[field];
            }else if(item2.func == 'page_data'){
                itemObj[field] = config.data[item2.key];
                if(itemObj[field]['data']){
                    itemObj[field] = itemObj[field]['data'];
                }
            }else if(item2.func == 'page_search'){
                itemObj[field] = NetManager.getUrlParam(field);
            }else if(item2.func == 'overwrite'){
                itemObj[item2.target] = mixObj[item2.source];
            }
        });
    }

    goPage(pageid){
        var path = this.conf.path.page[pageid]
        if(!path){
            return false
        }
        if(this.conf.host){
            path = this.conf.host + path
        }
        window.location.href = path
    }

    async start() {
        var dataOk = true
        var scanOk = true
        if(this.conf.dataSource){
            dataOk = await this.loadData()
        }
        scanOk = await this.scan()
        this.trigger('app:ready')
        this.inited = scanOk
        return {dataOk, scanOk}
    }

    ready(func){
        this.event('app:ready', func)
        return true
    }

    loading(show){
        let loading = this.element.get('loading')
        if(!loading){
            return
        }
        if(show){
            loading.show()
        }else{
            loading.hide()
        }
    }
    async loadData() {
        const that = this
        return that.get(that.conf.dataSource).then((res)=>{
            if(res.code != 0){
                if(res.code == 13){
                  that.handleTokenExpired(res)
                  return false
                }else if(res.redirect){
                    location.href = res.redirect
                }else{
                    if(!that.conf.loadDataErrorTip){
                        return false;
                    }
                    AppManager.alert(res.msg)
                    that.loadTemplate(['cube-notfound']).then(()=>{
                        var html = that.template('cube-notfound', {data: res})
                        $('main,.max-w-screen-2xl').eq(0).html(html)
                    })
                    return false;
                }
                return false;
            }

            $.extend(true, that.conf.data, res.data)
            if(res.data['page:attr']){
                $.extend(true, that.conf.attr, res.data['page:attr'])
                delete that.conf.data['page:attr']
            }

            if(res.data['page:info']){
                that.pageInfo = res.data['page:info']
                that.auth = that.pageInfo['user']
                if(!$('html').attr('class')){
                    $('html').attr('class', that.pageInfo.theme)
                }
            }
            return true;
        })
    }

    setTheme(theme){
        const that = this

        if(theme){
            localStorage.setItem('theme', theme)
        }else{
            theme = localStorage.getItem('theme')
        }

        if(theme && $('html').attr('class') != theme){
            $('html').attr('class', theme)
        }
    }

    setData(name, key, data){
        var oldData = this.conf.data
        if(name instanceof Object){
            this.conf.data = {...oldData, ...name}
            return true
        }

        if(!oldData[name]){
            oldData[name] = {}
        }
        if(!key){
            oldData[name] = data           
        }else if(key instanceof Object){
            oldData[name] = key          
        }else{
            oldData[name][key] = data
        }
        this.conf.data = oldData
        return true
    }

    setAttr(name, data){
        var oldData = this.conf.attr
        if(name instanceof Object){
            this.conf.attr = {...oldData, ...name}
            return true
        }

        if(!oldData[name]){
            oldData[name] = data
        }else{
            oldData[name] = {...oldData[name], ...data}
        }
        this.conf.attr = oldData
        return true
    }

    async scan(){
        var that = this
        var conf = that.conf;
        if(that.isScanLock){
            return false
        }
        that.isScanLock = true
        var nodes = $('.app_element');
        var templateNames = []
        $.each(nodes, function(index, node){
            node = $(node);
            var data = node.data()
            if(node.attr('slot')){
                return
            }
            if(node.parents('[slot]').length){
                return
            }
            let name = node.prop('tagName').toLowerCase();
            let element = data.element // || node.attr('data-element');
            if(element){
                name = element
            }
            let path = data.path // || node.attr('data-path');
            if(path){
                name = path + '/' + name
            }
            templateNames.push(name);

            let itemElement = data.itemElement // || node.attr('data-item-element')
            if(itemElement){
                let itemElementPath = data.itemElementPath // || node.attr('data-item-element-path')
                if(itemElementPath){
                    itemElement = itemElementPath + '/' + itemElement
                }
                templateNames.push(itemElement)
            }
        });

        if(that.firstScan){
            nodes = $('template, script[type="text/html"]');
            $.each(nodes, function(index, node){
                let name = node.id.toLowerCase().replace('-template','');
                that.checkTemplateLoaded.set(name,node);    
            });
    
            templateNames = templateNames.concat(conf.templateNames)
            that.firstScan = false
        }
        
        if(templateNames.length){
            templateNames = $.unique(templateNames)
            console.log('loadTemplate', templateNames)
            await that.loadTemplate(templateNames)
            that.render()
        }

        that.isScanLock = false

        if($('.app_element:not([slot])').length){
            return await that.scan()
        }
        
        return true
    }
    reloadByName(name, newData){
        const that = this
        // 遍历 that.elementData，找到所有element为 name 的元素
        that.elementData.forEach((data, id)=>{
            if(data.element == name){
                that.reloadById(id, newData)
            }
        })
    }
    reloadById(id, newData){
        const that = this
        var conf = that.conf;
        let parent = that.element.get(id)
        if(!parent){
            return false
        }
        let data = $.extend({}, that.elementData.get(id))

        if(data.initData){
            $.extend(data, conf.data[data.initData])
        }

        if(newData){
            $.extend(data, newData)
        }
        
        let newNode = $(that.template(data.element, data))
        // console.log(data.element, data, newNode)
        newNode.attr('data-comp', data.element)
        parent.replaceWith(newNode);

        var oldClass = that.instance.get(data.id)
        oldClass && oldClass.distory && oldClass.distory()

        let elementClass =AppManager.elementClass.get(data.element);
        if(elementClass){
            that.instance.set(data.id, new elementClass(that, newNode, data))
        }else if(data.net == true){
            var action = new AppElement(that, newNode, data)
            that.instance.set(data.id, action)
        }

        that.element.set(data.id, newNode)
        that.elementData.set(data.id, data)

        that.render()
    }

    render(){
        var that = this;
        var conf = that.conf;
        var nodes = $('.app_element');
        $.each(nodes, function(index, node){
            node = $(node);
            if(node.attr('slot')){
                return
            }
            if(node.parents('[slot]').length){
                return
            }
            let name = node.prop('tagName').toLowerCase();
            
            let data = node.data()
            if(data.element){
                name = data.element
            }else{
                data.element = name
            }

            if(conf.attr[name]){
                data = $.extend({}, conf.attr[name],  data)
            }

            if(data.initData){
                data = $.extend({}, conf.data[data.initData], data)
            }

            if(data.conf){
                data = $.extend(true, {}, data, data.conf)
            }

            if(data.notInit == 'true'){
                node.remove()
                return
            }

            console.log(name, data)

            let newNode = $(that.template(name, data))
            if(!data.id && !newNode.prop('id')){
                data.id = 'app_node_'+Math.random().toString(36).substr(2, 9)
                newNode.prop('id', data.id)
            }
            
            let content = node.html()
            if(content){
                data.content = content
                let contentEl = $('<div>'+content+'</div>')
                contentEl.children().each(function(index, node){
                    node = $(node)
                    let slot = node.attr('slot')
                    node.removeAttr('slot')
                    if(slot == 'true'){
                        newNode.find('slot').replaceWith(node);
                    }else{
                        let slotEl = newNode.find(`[slot="${slot}"]`)
                        slotEl.append(node);
                        slotEl.removeAttr('slot')
                    }
                })
                // contentEl = contentEl.removeAttr('slot');
                // newNode.find('slot').replaceWith(contentEl);
            }
            if(data.style){
                newNode[0].style = data.style 
            }
            newNode.attr('data-comp', name)
            node.replaceWith(newNode);
            that.element.set(data.id, newNode)
            that.elementData.set(data.id, data)

            try{
                let elementClass =AppManager.elementClass.get(name);
                let action = elementClass
                if(elementClass){
                    action = new elementClass(that, newNode, data)
                    that.instance.set(data.id, action)
                }else if(data.net == true){
                    action = new AppElement(that, newNode, data)
                    that.instance.set(data.id, action)
                }
            }catch(e){
                console.error(e)
            }
            
        });
    }
    template(name, data) {
        if(!this.checkTemplateLoaded.get(name)){
            console.error('template not exist! name:'+name)
            return ''
        }
        return template(name + '-template', data);
    }

    async loadTemplate(templateNames, ppath='') {
        let that = this
        let conf = that.conf;
        const promises = templateNames.map(item => {
            if(that.checkTemplateLoaded.get(item)){
                return Promise.resolve();
            }
            let parentPath = conf.path.tpl;
            if(ppath){
                parentPath = parentPath + ppath  + '/'
            }
            let filePath = parentPath + item + '.html'+'?v='+conf.v;

            console.log(filePath)

            var pro = new Promise((resolve, reject) => {
                $.ajax({
                    method:'GET',
                    url:filePath, 
                    dataType:'html'
                }).then(templateHtml => {
                    templateHtml = templateHtml.replace(/>\s+</g, '><').replace(/>\s+{/g, '>{').replace(/}\s+</g, '}<');
                    // 用原生方法将模板添加到body
                    let nodes = $(templateHtml).filter(function () {
                        return this.nodeType === 1;
                    });
                    nodes.appendTo(that.root);
                    nodes.each((index, node)=>{
                        let tagName = node.tagName.toLowerCase();
                        if(tagName == 'template' || (tagName == 'script' && node.type == 'text/html')){
                            let name = node.id.toLowerCase().replace('-template','');
                            that.checkTemplateLoaded.set(name,node);    
                        }
                    })
                    resolve()
                }).catch(error => {
                    console.error(`加载模板 ${item} 失败:`, error);
                    resolve();
                });
            });

            return pro
        });
        return await Promise.all(promises);
    }

    handler(handlerName, data){
        if(!this.conf.handler[handlerName]){
            console.error('handler not exist! name:'+handlerName)
            return data
        }
        return this.conf.handler[handlerName](data)
    }
}
AppManager.formatDate = Timer.format
AppManager.Element = AppElement
AppManager.getUrlParam = NetManager.getUrlParam
AppManager.getFormData = FormManager.getFormData
AppManager.setFormData = FormManager.setFormData
AppManager.disabled = FormManager.disabled
AppManager.emptyFormData = FormManager.emptyFormData
AppManager.alert = DialogManager.alert
AppManager.tip = DialogManager.tip
AppManager.confirm = DialogManager.confirm
AppManager.closeDialog = DialogManager.closeDialog
AppManager.closeDialogAll = DialogManager.closeDialogAll
// 默认配置
AppManager.defaults = {
    v:Math.ceil(Math.random()*100000),//Math.random().toString(36).substr(2, 9)
    templateNames: [],
    data:{},
    attr:{},
    handler:{},
    path: {
        page:{},
        tpl: ''
    }
};
window.AppManager = AppManager;

