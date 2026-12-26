export class Constants {
  static API_GET_TAGS = '/D2_prompt-selector/get_tags';
  // サンプル画像の配信ベース URL（prompt_images/ を配信）
  static IMAGE_BASE_URL = '/D2_prompt-selector/images/';
  // ComfyUI 標準ボタンクラス
  // static CSS_CLASS_BUTTON_BASE =
  //   'inline-flex items-center justify-center cursor-pointer touch-manipulation appearance-none border-none text-sm font-inter transition-colors h-8 rounded-lg px-4 font-light';
  static CSS_CLASS_BUTTON_BASE =
    'inline-flex cursor-pointer touch-manipulation appearance-none items-center justify-center rounded-md border-none font-inter text-sm whitespace-nowrap transition-colors px-4 font-light h-8';
  static CSS_CLASS_BUTTON_PRIMARY = ' text-foreground bg-primary hover:bg-primary/90';
  static CSS_CLASS_BUTTON_SECONDARY = ' text-foreground bg-secondary hover:bg-accent';
  static CSS_CLASS_BUTTON_DESTRUCTIVE = 'text-foreground bg-destructive hover:bg-destructive/90';
  static CSS_CLASS_INPUT = 'flex h-10 min-w-0 appearance-none rounded-lg border-none bg-secondary px-4 py-2 text-sm text-foreground placeholder:text-muted-foreground focus-visible:ring-1 focus-visible:ring-ring focus-visible:outline-none disabled:pointer-events-none disabled:opacity-50 aria-invalid:ring-1 aria-invalid:ring-destructive';
  static CSS_CLASS_SELECT = 'flex h-10 min-w-0 appearance-none rounded-lg border-none bg-secondary px-4 py-2 text-sm text-foreground placeholder:text-muted-foreground focus-visible:ring-1 focus-visible:ring-ring focus-visible:outline-none disabled:pointer-events-none disabled:opacity-50 aria-invalid:ring-1 aria-invalid:ring-destructive';

    // アイコン
  static ICON_SEARCH = '🔍';
  // Settings
  static D2_PS_SETTING_LOCATION_ID = 'D2.PromptSelector.ShowButtonLocation';
  static D2_PS_SETTING_LOCATION_DEFAULT = 'left-bottom';
  static D2_PS_SETTING_X_MARGIN_ID = 'D2.PromptSelector.ShowButtonHorizontalMargin';
  static D2_PS_SETTING_X_MARGIN_DEFAULT = 50;
  static D2_PS_SETTING_Y_MARGIN_ID = 'D2.PromptSelector.ShowButtonVerticalMargin';
  static D2_PS_SETTING_Y_MARGIN_DEFAULT = 10;
  static D2_PS_SETTING_BACKUP_COUNT_ID = 'D2.PromptSelector.BackupCount';
  static D2_PS_SETTING_BACKUP_COUNT_DEFAULT = 10;
  // Autocomplete Plus 用 CSV エクスポート
  static D2_PS_SETTING_CSV_ENABLED_ID = 'D2.PromptSelector.CsvExport.Enabled';
  static D2_PS_SETTING_CSV_ENABLED_DEFAULT = false;
  static D2_PS_SETTING_CSV_CATEGORY_ID = 'D2.PromptSelector.CsvExport.Category';
  static D2_PS_SETTING_CSV_CATEGORY_DEFAULT = 5;
  static D2_PS_SETTING_CSV_COUNT_ID = 'D2.PromptSelector.CsvExport.Count';
  static D2_PS_SETTING_CSV_COUNT_DEFAULT = 10000;
  static D2_PS_SETTING_CSV_TARGET_ID = 'D2.PromptSelector.CsvExport.TargetFiles';
  static D2_PS_SETTING_CSV_TARGET_DEFAULT = '';
  static D2_PS_SETTING_CSV_EXCLUDE_ID = 'D2.PromptSelector.CsvExport.ExcludeFiles';
  static D2_PS_SETTING_CSV_EXCLUDE_DEFAULT = '';
}
