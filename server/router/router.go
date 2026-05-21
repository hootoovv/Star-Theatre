package router

import (
        "startheatre/config"
        "startheatre/handlers"
        "io/fs"
        "net/http"

        "github.com/gin-gonic/gin"
        "gorm.io/gorm"
)

func SetupRouter(db *gorm.DB, frontendFS fs.FS) *gin.Engine {
        r := gin.Default()

        // Serve cover images as static files
        cfg := config.AppConfig
        r.Static("/images", cfg.Cover.Dir)

        // API group
        dramaHandler := handlers.NewDramaHandler(db)
        api := r.Group("/api")
        {
                api.GET("/dramas", dramaHandler.ListDramas)
                api.GET("/dramas/:id", dramaHandler.GetDramaDetail)
                api.GET("/home", dramaHandler.GetHome)
                api.GET("/search", dramaHandler.SearchDramas)
        }

        // Serve embedded frontend files
        if frontendFS != nil {
                fileServer := http.FileServer(http.FS(frontendFS))
                r.NoRoute(func(c *gin.Context) {
                        // Try to serve the static file first
                        path := c.Request.URL.Path
                        // Try opening the file from the embedded FS
                        if path != "/" {
                                // Check if file exists in embedded FS
                                f, err := frontendFS.Open(path[1:]) // Remove leading /
                                if err == nil {
                                        f.Close()
                                        fileServer.ServeHTTP(c.Writer, c.Request)
                                        return
                                }
                        }
                        // Fallback to index.html for SPA routing
                        c.Request.URL.Path = "/"
                        fileServer.ServeHTTP(c.Writer, c.Request)
                })
        }

        return r
}
