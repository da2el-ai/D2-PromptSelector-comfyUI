<script lang="ts">
    import { Constants } from '../Constants';
    import {
        backupCount,
        csvExportEnabled,
        csvTargetFiles,
        csvExcludeFiles,
        csvCategory,
        csvCount,
    } from '../stores/settings';
    import { syncCsvExport } from '../utils';
    import { initLocale } from '../i18n';

    export let app: any;
    export let onToggle: () => void;

    let location = Constants.D2_PS_SETTING_LOCATION_DEFAULT;
    let xMargin = Constants.D2_PS_SETTING_X_MARGIN_DEFAULT;
    let yMargin = Constants.D2_PS_SETTING_Y_MARGIN_DEFAULT;

    $: style = (() => {
        const base = 'left: auto; right: auto; top: auto; bottom: auto;';
        if (location === 'left-bottom') return `${base} left: ${xMargin}px; bottom: ${yMargin}px;`;
        if (location === 'left-top') return `${base} left: ${xMargin}px; top: ${yMargin}px;`;
        if (location === 'right-top') return `${base} right: ${xMargin}px; top: ${yMargin}px;`;
        if (location === 'right-bottom') return `${base} right: ${xMargin}px; bottom: ${yMargin}px;`;
        return base;
    })();

    export function setup() {
        // i18n 辞書の読み込みはバックグラウンドで開始。ShowButton の文字は `PS` 固定のため、
        // 読み込み完了前に描画されても問題にならない。
        void initLocale(app);

        // Autocomplete Plus 用 CSV エクスポート（custom_nodes/ComfyUI-Autocomplete-Plus/data/ がある場合のみ動作）

        app.ui.settings.addSetting({
            id: Constants.D2_PS_SETTING_CSV_EXCLUDE_ID,
            name: 'Autocomplete Plus: Exclude Files (comma separated)',
            type: 'text',
            defaultValue: Constants.D2_PS_SETTING_CSV_EXCLUDE_DEFAULT,
            onChange(value: string) {
                csvExcludeFiles.set(value ?? '');
                void syncCsvExport();
            },
        });

        app.ui.settings.addSetting({
            id: Constants.D2_PS_SETTING_CSV_TARGET_ID,
            name: 'Autocomplete Plus: Target Files (comma separated, empty = all)',
            type: 'text',
            defaultValue: Constants.D2_PS_SETTING_CSV_TARGET_DEFAULT,
            onChange(value: string) {
                csvTargetFiles.set(value ?? '');
                void syncCsvExport();
            },
        });

        app.ui.settings.addSetting({
            id: Constants.D2_PS_SETTING_CSV_CATEGORY_ID,
            name: 'Autocomplete Plus: CSV Category',
            type: 'number',
            defaultValue: Constants.D2_PS_SETTING_CSV_CATEGORY_DEFAULT,
            onChange(value: number) {
                csvCategory.set(value);
                void syncCsvExport();
            },
        });

        app.ui.settings.addSetting({
            id: Constants.D2_PS_SETTING_CSV_COUNT_ID,
            name: 'Autocomplete Plus: CSV Count',
            type: 'number',
            defaultValue: Constants.D2_PS_SETTING_CSV_COUNT_DEFAULT,
            onChange(value: number) {
                csvCount.set(value);
                void syncCsvExport();
            },
        });

        app.ui.settings.addSetting({
            id: Constants.D2_PS_SETTING_CSV_ENABLED_ID,
            name: 'Autocomplete Plus: Export CSV',
            type: 'boolean',
            defaultValue: Constants.D2_PS_SETTING_CSV_ENABLED_DEFAULT,
            onChange(value: boolean) {
                csvExportEnabled.set(value);
                void syncCsvExport();
            },
        });

        app.ui.settings.addSetting({
            id: Constants.D2_PS_SETTING_BACKUP_COUNT_ID,
            name: 'Backup Count (0 = disabled, max 100)',
            type: 'number',
            defaultValue: Constants.D2_PS_SETTING_BACKUP_COUNT_DEFAULT,
            onChange(value: number) {
                backupCount.set(value);
            },
        });

        app.ui.settings.addSetting({
            id: Constants.D2_PS_SETTING_X_MARGIN_ID,
            name: 'ShowButton Horizontal Margin(px)',
            type: 'number',
            defaultValue: Constants.D2_PS_SETTING_X_MARGIN_DEFAULT,
            onChange(value: number) {
                xMargin = value;
            },
        });

        app.ui.settings.addSetting({
            id: Constants.D2_PS_SETTING_Y_MARGIN_ID,
            name: 'ShowButton Vertical Margin(px)',
            type: 'number',
            defaultValue: Constants.D2_PS_SETTING_Y_MARGIN_DEFAULT,
            onChange(value: number) {
                yMargin = value;
            },
        });

        app.ui.settings.addSetting({
            id: Constants.D2_PS_SETTING_LOCATION_ID,
            name: 'ShowButton Location',
            type: 'combo',
            options: [
                { value: 'left-top', text: 'Left Top' },
                { value: 'left-bottom', text: 'Left Bottom' },
                { value: 'right-top', text: 'Right Top' },
                { value: 'right-bottom', text: 'Right Bottom' },
            ],
            defaultValue: Constants.D2_PS_SETTING_LOCATION_DEFAULT,
            onChange(value: string) {
                location = value;
            },
        });
    }
</script>

<button
    class="{Constants.CSS_CLASS_BUTTON_BASE} {Constants.CSS_CLSSS_BUTTON_PRIMARY} d2ps-show-button"
    data-location={location}
    {style}
    on:click={onToggle}
>
    PS
</button>
