package models

import "time"

// Drama represents the main drama table
type Drama struct {
	ID                 uint      `gorm:"primaryKey;autoIncrement" json:"id"`
	ChannelType        string    `gorm:"not null" json:"channel_type"`
	Title              string    `gorm:"not null" json:"title"`
	Year               *int      `json:"year"`
	EpisodeCount       *int      `json:"episode_count"`
	EpisodeStatus      *string   `json:"episode_status"`
	UpdateTime         *string   `json:"update_time"`
	ReleaseDate        *string   `json:"release_date"`
	ReleaseLocation    *string   `json:"release_location"`
	Duration           *string   `json:"duration"`
	DoubanScore        *float64  `json:"douban_score"`
	DoubanLink         *string   `json:"douban_link"`
	IMDBScore          *float64  `gorm:"column:imdb_score" json:"imdb_score"`
	IMDBLink           *string   `gorm:"column:imdb_link" json:"imdb_link"`
	MALScore           *float64  `gorm:"column:mal_score" json:"mal_score"`
	MALLink            *string   `gorm:"column:mal_link" json:"mal_link"`
	RottenTomatoesScore *int     `gorm:"column:rottentomatoes_score" json:"rottentomatoes_score"`
	RottenTomatoesLink  *string  `gorm:"column:rottentomatoes_link" json:"rottentomatoes_link"`
	Synopsis           *string   `json:"synopsis"`
	CoverFilename      *string   `json:"cover_filename"`
	OriginID           string    `gorm:"not null;unique" json:"origin_id"`
	CreatedAt          time.Time `gorm:"autoCreateTime" json:"created_at"`

	// Relations (not stored in DB, used for eager loading)
	Directors     []Director    `gorm:"many2many:drama_director" json:"directors,omitempty"`
	Screenwriters []Screenwriter `gorm:"many2many:drama_screenwriter" json:"screenwriters,omitempty"`
	Actors        []Actor       `gorm:"many2many:drama_actor" json:"actors,omitempty"`
	Genres        []Genre       `gorm:"many2many:drama_genre" json:"genres,omitempty"`
	Regions       []Region      `gorm:"many2many:drama_region" json:"regions,omitempty"`
	Languages     []Language    `gorm:"many2many:drama_language" json:"languages,omitempty"`
	Aliases       []Alias       `gorm:"many2many:drama_alias" json:"aliases,omitempty"`
	OnlineURLs    []OnlineURL   `gorm:"many2many:drama_online_url" json:"online_urls,omitempty"`
	MagnetURLs    []MagnetURL   `gorm:"many2many:drama_magnet_url" json:"magnet_urls,omitempty"`
	CloudDrives   []CloudDrive  `gorm:"many2many:drama_cloud_drive" json:"cloud_drives,omitempty"`
}

func (Drama) TableName() string { return "drama" }

// Director lookup table
type Director struct {
	ID   uint   `gorm:"primaryKey;autoIncrement" json:"id"`
	Name string `gorm:"unique" json:"name"`
}

func (Director) TableName() string { return "director" }

// Screenwriter lookup table
type Screenwriter struct {
	ID   uint   `gorm:"primaryKey;autoIncrement" json:"id"`
	Name string `gorm:"unique" json:"name"`
}

func (Screenwriter) TableName() string { return "screenwriter" }

// Actor lookup table
type Actor struct {
	ID   uint   `gorm:"primaryKey;autoIncrement" json:"id"`
	Name string `gorm:"unique" json:"name"`
}

func (Actor) TableName() string { return "actor" }

// Genre lookup table
type Genre struct {
	ID   uint   `gorm:"primaryKey;autoIncrement" json:"id"`
	Name string `gorm:"unique" json:"name"`
}

func (Genre) TableName() string { return "genre" }

// Region lookup table
type Region struct {
	ID   uint   `gorm:"primaryKey;autoIncrement" json:"id"`
	Name string `gorm:"unique" json:"name"`
}

func (Region) TableName() string { return "region" }

// Language lookup table
type Language struct {
	ID   uint   `gorm:"primaryKey;autoIncrement" json:"id"`
	Name string `gorm:"unique" json:"name"`
}

func (Language) TableName() string { return "language" }

// Alias lookup table
type Alias struct {
	ID         uint   `gorm:"primaryKey;autoIncrement" json:"id"`
	AliasName  string `gorm:"unique;column:alias_name" json:"alias_name"`
}

func (Alias) TableName() string { return "alias" }

// OnlineURL table
type OnlineURL struct {
	ID           uint    `gorm:"primaryKey;autoIncrement" json:"id"`
	Platform     string  `json:"platform"`
	EpisodeIndex *int    `json:"episode_index"`
	URL          string  `gorm:"unique" json:"url"`
}

func (OnlineURL) TableName() string { return "online_url" }

// MagnetURL table
type MagnetURL struct {
	ID           uint    `gorm:"primaryKey;autoIncrement" json:"id"`
	Resolution   *string `json:"resolution"`
	EpisodeIndex *int    `json:"episode_index"`
	DisplayName  *string `json:"display_name"`
	URL          string  `gorm:"unique" json:"url"`
}

func (MagnetURL) TableName() string { return "magnet_url" }

// CloudDrive table
type CloudDrive struct {
	ID           uint    `gorm:"primaryKey;autoIncrement" json:"id"`
	Platform     string  `json:"platform"`
	EpisodeIndex *int    `json:"episode_index"`
	DisplayName  *string `json:"display_name"`
	URL          string  `gorm:"unique" json:"url"`
}

func (CloudDrive) TableName() string { return "cloud_drive" }

// --- Relationship table models (for raw query usage) ---

type DramaDirector struct {
	DramaID    uint `gorm:"primaryKey"`
	DirectorID uint `gorm:"primaryKey"`
}

func (DramaDirector) TableName() string { return "drama_director" }

type DramaScreenwriter struct {
	DramaID       uint `gorm:"primaryKey"`
	ScreenwriterID uint `gorm:"primaryKey"`
}

func (DramaScreenwriter) TableName() string { return "drama_screenwriter" }

type DramaActor struct {
	DramaID uint `gorm:"primaryKey"`
	ActorID uint `gorm:"primaryKey"`
}

func (DramaActor) TableName() string { return "drama_actor" }

type DramaGenre struct {
	DramaID uint `gorm:"primaryKey"`
	GenreID uint `gorm:"primaryKey"`
}

func (DramaGenre) TableName() string { return "drama_genre" }

type DramaRegion struct {
	DramaID  uint `gorm:"primaryKey"`
	RegionID uint `gorm:"primaryKey"`
}

func (DramaRegion) TableName() string { return "drama_region" }

type DramaLanguage struct {
	DramaID    uint `gorm:"primaryKey"`
	LanguageID uint `gorm:"primaryKey"`
}

func (DramaLanguage) TableName() string { return "drama_language" }

type DramaAlias struct {
	DramaID uint `gorm:"primaryKey"`
	AliasID uint `gorm:"primaryKey"`
}

func (DramaAlias) TableName() string { return "drama_alias" }

type DramaOnlineURL struct {
	DramaID     uint `gorm:"primaryKey"`
	OnlineURLID uint `gorm:"primaryKey"`
}

func (DramaOnlineURL) TableName() string { return "drama_online_url" }

type DramaMagnetURL struct {
	DramaID     uint `gorm:"primaryKey"`
	MagnetURLID uint `gorm:"primaryKey"`
}

func (DramaMagnetURL) TableName() string { return "drama_magnet_url" }

type DramaCloudDrive struct {
	DramaID      uint `gorm:"primaryKey"`
	CloudDriveID uint `gorm:"primaryKey"`
}

func (DramaCloudDrive) TableName() string { return "drama_cloud_drive" }
