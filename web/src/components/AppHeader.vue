<template>
  <header class="app-header">
    <div class="header-inner">
      <div class="header-left" @click="goHome">
        <el-icon :size="24" class="logo-icon"><Star /></el-icon>
        <span class="site-name">星空剧场</span>
      </div>
      <nav class="header-nav">
        <router-link
          v-for="item in menuItems"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ active: isActive(item.name) }"
        >
          {{ item.name }}
        </router-link>
      </nav>
      <div class="header-right">
        <el-input
          v-model="searchKeyword"
          placeholder="搜索影视..."
          class="search-input"
          :prefix-icon="Search"
          clearable
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-button
          class="theme-toggle"
          :icon="themeStore.isDark ? Sunny : Moon"
          circle
          @click="themeStore.toggleTheme()"
          title="切换主题"
        />
      </div>
    </div>
  </header>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useThemeStore } from '@/stores/theme'
import { Star, Search, Moon, Sunny } from '@element-plus/icons-vue'

const router = useRouter()
const route = useRoute()
const themeStore = useThemeStore()
const searchKeyword = ref('')

const menuItems = [
  { name: '首页', path: '/' },
  { name: '电影', path: '/电影' },
  { name: '电视剧', path: '/电视剧' },
  { name: '短剧', path: '/短剧' },
  { name: '动漫', path: '/动漫' },
  { name: '综艺', path: '/综艺' },
]

function isActive(name: string): boolean {
  if (name === '首页') {
    return route.path === '/'
  }
  return route.path === `/${name}`
}

function goHome() {
  router.push('/')
}

function handleSearch() {
  const keyword = searchKeyword.value.trim()
  if (keyword) {
    router.push({ path: route.path === '/' ? '/电影' : route.path, query: { keyword } })
  } else {
    const query = { ...route.query }
    delete query.keyword
    router.push({ path: route.path, query })
  }
}
</script>

<style scoped>
.app-header {
  background-color: var(--bg-header);
  position: sticky;
  top: 0;
  z-index: 1000;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
}

.header-inner {
  max-width: 1400px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  height: 56px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  flex-shrink: 0;
}

.logo-icon {
  color: var(--accent-color);
}

.site-name {
  font-size: 22px;
  font-weight: 700;
  color: #ffffff;
  letter-spacing: 2px;
  white-space: nowrap;
}

.header-nav {
  display: flex;
  align-items: center;
  gap: 8px;
}

.nav-item {
  color: #c0c4cc;
  font-size: 15px;
  padding: 6px 16px;
  border-radius: 4px;
  transition: all 0.2s ease;
  white-space: nowrap;
  text-decoration: none;
}

.nav-item:hover {
  color: #ffffff;
  background-color: rgba(255, 255, 255, 0.1);
}

.nav-item.active {
  color: var(--accent-color);
  background-color: rgba(230, 162, 60, 0.15);
  font-weight: 600;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.search-input {
  width: 220px;
}

.search-input :deep(.el-input__wrapper) {
  background-color: rgba(255, 255, 255, 0.1);
  box-shadow: none;
  border-radius: 20px;
}

.search-input :deep(.el-input__wrapper:hover),
.search-input :deep(.el-input__wrapper.is-focus) {
  background-color: rgba(255, 255, 255, 0.15);
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.2);
}

.search-input :deep(.el-input__inner) {
  color: #ffffff;
}

.search-input :deep(.el-input__inner::placeholder) {
  color: rgba(255, 255, 255, 0.5);
}

.search-input :deep(.el-input__prefix .el-icon) {
  color: rgba(255, 255, 255, 0.5);
}

.search-input :deep(.el-input__clear) {
  color: rgba(255, 255, 255, 0.5);
}

.theme-toggle {
  background-color: rgba(255, 255, 255, 0.1);
  border: none;
  color: #c0c4cc;
}

.theme-toggle:hover {
  background-color: rgba(255, 255, 255, 0.2);
  color: var(--accent-color);
}

@media (max-width: 900px) {
  .header-inner {
    padding: 0 12px;
    height: 56px;
  }
  .site-name {
    font-size: 18px;
  }
  .header-nav {
    gap: 2px;
  }
  .nav-item {
    padding: 4px 10px;
    font-size: 13px;
  }
  .search-input {
    width: 140px;
  }
}

@media (max-width: 640px) {
  .header-nav {
    display: none;
  }
  .search-input {
    width: 120px;
  }
}
</style>
