package main

import (
	"embed"
	"fmt"
	"io/fs"
	"log"
	"net/http"
	"os"

	"startheatre/config"
	"startheatre/router"

	"github.com/glebarez/sqlite"
	"gorm.io/gorm"
	"gorm.io/gorm/logger"
)

//go:embed all:frontend
var embeddedFrontend embed.FS

func main() {
	// Load configuration
	cfg := config.Load("config.yaml")

	// Initialize database
	db, err := gorm.Open(sqlite.Open(cfg.Database.Path), &gorm.Config{
		Logger: logger.Default.LogMode(logger.Silent),
	})
	if err != nil {
		log.Fatalf("Failed to connect to database: %v", err)
	}

	// Set connection pool settings for SQLite
	sqlDB, err := db.DB()
	if err != nil {
		log.Fatalf("Failed to get underlying sql.DB: %v", err)
	}
	sqlDB.SetMaxOpenConns(1)

	// Ensure cover directory exists
	if err := os.MkdirAll(cfg.Cover.Dir, 0755); err != nil {
		log.Fatalf("Failed to create cover directory: %v", err)
	}

	// Get the embedded frontend subdirectory
	var routeFS fs.FS
	subFS, err := fs.Sub(embeddedFrontend, "frontend")
	if err == nil {
		// Check if the embedded frontend has actual content (more than just .gitkeep)
		hasContent := false
		fs.WalkDir(subFS, ".", func(path string, d fs.DirEntry, err error) error {
			if err != nil {
				return nil
			}
			if !d.IsDir() && path != ".gitkeep" {
				hasContent = true
			}
			return nil
		})
		if hasContent {
			routeFS = subFS
		}
	}

	// Setup router
	r := router.SetupRouter(db, routeFS)

	// Start server
	addr := fmt.Sprintf(":%d", cfg.Server.Port)
	log.Printf("星空剧场 server starting on %s", addr)
	log.Printf("Database: %s", cfg.Database.Path)
	log.Printf("Cover directory: %s", cfg.Cover.Dir)

	if err := r.Run(addr); err != nil && err != http.ErrServerClosed {
		log.Fatalf("Failed to start server: %v", err)
	}
}
