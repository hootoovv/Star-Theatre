package config

import (
	"os"

	"gopkg.in/yaml.v3"
)

type Config struct {
	Server   ServerConfig   `yaml:"server"`
	Database DatabaseConfig `yaml:"database"`
	Cover    CoverConfig    `yaml:"cover"`
}

type ServerConfig struct {
	Port int `yaml:"port"`
}

type DatabaseConfig struct {
	Path string `yaml:"path"`
}

type CoverConfig struct {
	Dir string `yaml:"dir"`
}

var AppConfig *Config

func Load(configPath string) *Config {
	cfg := &Config{
		Server: ServerConfig{
			Port: 8080,
		},
		Database: DatabaseConfig{
			Path: "./qnmp4.db",
		},
		Cover: CoverConfig{
			Dir: "./cover",
		},
	}

	data, err := os.ReadFile(configPath)
	if err == nil {
		_ = yaml.Unmarshal(data, cfg)
	}

	AppConfig = cfg
	return cfg
}
