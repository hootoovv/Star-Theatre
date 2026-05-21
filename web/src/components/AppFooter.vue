<template>
  <footer class="app-footer">
    <div class="footer-inner">
      <p class="disclaimer">
        所有资源均收集自互联网，没有提供影片资源存储，也未参与录制、上传。若本站收录的资源涉及您的版权或知识产权或其他利益，请附上版权证明邮件告知。
      </p>
      <a href="mailto:admin@startheatre.com" class="email">admin@startheatre.com</a>
    </div>
  </footer>
</template>

<script setup lang="ts">
</script>

<style scoped>
.app-footer {
  background-color: var(--bg-footer);
  padding: 12px 0;
  margin-top: auto;
}

.footer-inner {
  max-width: 1400px;
  margin: 0 auto;
  padding: 0 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
}

.disclaimer {
  color: var(--text-footer);
  font-size: 12px;
  line-height: 1.8;
  max-width: 900px;
  flex: 1;
}

.email {
  color: var(--accent-color);
  font-size: 13px;
  white-space: nowrap;
  transition: opacity 0.2s;
}

.email:hover {
  opacity: 0.8;
}

@media (max-width: 640px) {
  .footer-inner {
    flex-direction: column;
    text-align: center;
  }
  .disclaimer {
    max-width: 100%;
  }
}
</style>
