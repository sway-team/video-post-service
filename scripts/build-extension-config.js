#!/usr/bin/env node

/**
 * 构建扩展配置脚本
 * 用于在部署时替换 Chrome 扩展配置中的占位符
 */

const fs = require('fs');
const path = require('path');

// 读取环境变量
const config = {
  API_BASE_URL: process.env.API_BASE_URL || 'http://localhost:5000/api',
  ADMIN_URL: process.env.ADMIN_URL || 'http://localhost:5000'
};

// 读取配置文件模板
const configPath = path.join(__dirname, '../chrome-extension/config.js');
let configContent = fs.readFileSync(configPath, 'utf8');

// 替换配置值
configContent = configContent.replace(
  /API_BASE_URL: '[^']*'/g,
  `API_BASE_URL: '${config.API_BASE_URL}'`
);

configContent = configContent.replace(
  /ADMIN_URL: '[^']*'/g,
  `ADMIN_URL: '${config.ADMIN_URL}'`
);


// 写回配置文件
fs.writeFileSync(configPath, configContent);

console.log('Chrome 扩展配置已更新:');
console.log('- API_BASE_URL:', config.API_BASE_URL);
console.log('- ADMIN_URL:', config.ADMIN_URL);
