<script lang="ts">
    import { Constants } from '../Constants';
    import { t } from '../i18n';

    // 追加ダイアログを開くコールバック
    export let onClick: () => void;
    // ツールチップ（追加先がカテゴリかタブかを示す）
    export let title: string;
</script>

<span class="d2ps-btn-wrapper">
    <button
        class="{Constants.CSS_CLASS_BUTTON_BASE} {Constants.CSS_CLSSS_BUTTON_SECONDARY} d2ps-btn d2ps-btn--add"
        {title}
        on:click={onClick}
    >
        {$t('button.add')}
    </button>
</span>
