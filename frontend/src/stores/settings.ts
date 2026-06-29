import { writable } from 'svelte/store';
import { Constants } from '../Constants';

// ComfyUI 設定「Backup Count」と同期するストア。
// ShowButton.svelte の setup() 内で onChange ハンドラから更新する。
// 書き込み系 API 呼び出し時に backup_count としてボディに含める。
export const backupCount = writable<number>(Constants.D2_PS_SETTING_BACKUP_COUNT_DEFAULT);

// Autocomplete Plus 用 CSV エクスポート設定と同期するストア。
// ShowButton.svelte の onChange から更新し、書き込み系 API 呼び出し時に
// csv_export_enabled / csv_target_files / csv_exclude_files としてボディに含める。
export const csvExportEnabled = writable<boolean>(Constants.D2_PS_SETTING_CSV_ENABLED_DEFAULT);
export const csvTargetFiles = writable<string>(Constants.D2_PS_SETTING_CSV_TARGET_DEFAULT);
export const csvExcludeFiles = writable<string>(Constants.D2_PS_SETTING_CSV_EXCLUDE_DEFAULT);
// CSV の category / count 列に書き込む値（Autocomplete Plus の優先度調整用）。
export const csvCategory = writable<number>(Constants.D2_PS_SETTING_CSV_CATEGORY_DEFAULT);
export const csvCount = writable<number>(Constants.D2_PS_SETTING_CSV_COUNT_DEFAULT);
