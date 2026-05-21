<template>
  <div class="app-wrapper" :class="{ 'dark-mode': themeStore.isDark }">
    <AppHeader />
    <main class="app-main">
      <router-view v-slot="{ Component }">
        <keep-alive :include="['Channel']">
          <component :is="Component" />
        </keep-alive>
      </router-view>
    </main>
    <AppFooter />
  </div>
</template>

<script setup lang="ts">
import { useThemeStore } from '@/stores/theme'
import AppHeader from '@/components/AppHeader.vue'
import AppFooter from '@/components/AppFooter.vue'

const themeStore = useThemeStore()
</script>

<style scoped>
.app-wrapper {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background-color: var(--bg-secondary);
  transition: background-color 0.3s ease;
}

.app-main {
  flex: 1;
  width: 100%;
}
</style>
